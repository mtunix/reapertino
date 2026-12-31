#!/usr/bin/env python3
"""Smart Controls: test_smart.py engine (layouts, storing, turning, undo, automation, with REAPER's own plug-ins), records [seed ...] (own layouts under random work, against a list in Python), panel, more, fine (mouse and keys), hold (the panel
is lost while a knob is held and automation is written), look [variant scale], edges (automation, states, things that vanish, cost), plugins [name ...] (every control of every prepared layout in the real plug-ins of ~/.vst3; each is skipped when it is not
installed), late [name ...] (plug-ins that tell REAPER old values), heard [name ...] (renders every prepared knob at both ends), samplers (DecentSampler and sfizz: knobs with the names of the sound).

The real plug-ins see your home folder read-only, with a copy of ~/.u-he in its place: some of them find it without HOME and write there."""

from common import *
import re, shutil, struct

REAL = os.path.expanduser("~")
ENGINE = os.environ.get("SMART_ENGINE") or ROOT + "/scripts/reapertino_smart_engine.lua"
VST3 = [
    "Surge XT",
    "Surge XT Effects",
    "Dexed",
    "Vital",
    "Odin2",
    "TAL-U-NO-LX-V2",
    "Six Sines",
    "DragonflyEarlyReflections",
    "DragonflyHallReverb",
    "DragonflyPlateReverb",
    "DragonflyRoomReverb",
    "CHOWTapeModel",
    "u-he/Diva",
    "u-he/Hive",
    "DecentSampler",
    "sfizz",
    "Cardinal",
]
# helpers inside REAPER: E the engine, T(i) track i, ctl(label) a control of the layout of track 1,
# shown(L) the layout as a text
LUA = """local r=reaper local function T(i) return i==0 and r.GetMasterTrack(0) or r.GetTrack(0,i-1) end
local function lay(i) return E.layout(T(i or 1)) end
local function ctl(label,n,i) n=n or 1 for _,b in ipairs(lay(i).blocks) do for _,g in ipairs(b.groups) do for _,c in ipairs(g) do if c.label==label then n=n-1 if n==0 then return c,b end end end end end end
local function shown(i) local o={} for _,b in ipairs(lay(i).blocks) do o[#o+1]="["..b.name.." "..b.source.." "..b.state.."]" for _,g in ipairs(b.groups) do local q={} for _,c in ipairs(g) do q[#q+1]=c.label..(c.kind~="knob" and "("..c.kind..")" or "") end o[#o+1]=g.title..": "..table.concat(q,",") end end return table.concat(o," ") end
"""


def walled(r):
    """real plug-ins: REAPER runs with the home folder read-only, only the lab can be written"""
    h = r.dir + "/home"
    os.makedirs(h + "/.vst3", exist_ok=True)
    for p in VST3:
        if os.path.isdir(f"{REAL}/.vst3/{p}.vst3"):
            os.symlink(f"{REAL}/.vst3/{p}.vst3", f"{h}/.vst3/{os.path.basename(p)}.vst3")
    uhe = os.path.isdir(REAL + "/.u-he")
    if uhe:
        shutil.copytree(REAL + "/.u-he", h + "/.u-he")
    t = open(r.dir + "/reaper.ini").read()
    open(r.dir + "/reaper.ini", "w").write(
        "\n".join(
            "vstpath64=" + h + "/.vst3" if l.startswith("vstpath64=") else l for l in t.split("\n")
        )
    )
    if uhe:
        r.over = [(h + "/.u-he", REAL + "/.u-he")]


def test_plugins(T, only):
    if not shutil.which("bwrap"):
        print("  bwrap is missing, real plug-ins are not started")
        return
    r = lab(ini={"undomaxmem": 100})
    walled(r)
    with r:
        L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        r.lua(f'E=dofile("{ENGINE}") reaper.InsertTrackAtIndex(0,true)')
        have = dict(
            l.split("\t")[::-1]
            for l in L(
                'local o,i={},0 while true do local ok,n=r.EnumInstalledFX(i) if not ok then break end i=i+1 o[#o+1]=n.."\\t"..E.key(n) end return table.concat(o,"\\n")'
            ).split("\n")
        )
        for keys, n in [
            l.split("\t")
            for l in L(
                'local o={} for _,s in ipairs(dofile("'
                + ROOT
                + '/scripts/reapertino_smart_sets.lua")) do local n=0 for _,g in ipairs(s.groups) do for i=2,#g do if not g[i].live then n=n+1 end end end o[#o+1]=s.keys.."\\t"..n end return table.concat(o,"\\n")'
            ).split("\n")
        ]:
            k = next((k for k in keys.split() if k in have), None)
            if not k:
                print("  not installed, skipped:", keys)
                continue
            if only and not any(o.lower() in have[k].lower() for o in only):
                continue
            q = L(
                f'local t=T(1) while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end r.TrackFX_AddByName(t,[==[{have[k]}]==],false,-1) r.TrackFX_SetNamedConfigParm(t,0,"x","") local L=lay() local b=L.blocks[1] local n,bad,o=0,{{}},{{}} '
                "for _,g in ipairs(b.groups) do for _,c in ipairs(g) do if not c.live then n=n+1 end local m=c.maps[1] local _,name=r.TrackFX_GetParamName(t,0,m.p) "
                'if not c.live and name~=m.name then bad[#bad+1]=c.label..": turns "..name end '
                'if c.kind=="knob" then local seen={} for _,x in ipairs{.13,.37,.62,.91} do E.jump(t,c,x) local v=r.TrackFX_GetParamNormalized(t,0,m.p) local till=r.time_precise()+.3 while math.abs(v-x^c.curve)>.14 and r.time_precise()<till do v=r.TrackFX_GetParamNormalized(t,0,m.p) end local _,s=r.TrackFX_FormatParamValueNormalized(t,0,m.p,v,"") if s=="" then _,s=r.TrackFX_GetFormattedParamValue(t,0,m.p,"") end seen[v]=true if E.shown(t,c)~=E.tidy(s) then bad[#bad+1]=c.label.." shows "..E.shown(t,c).." for "..s end if math.abs(v-x^c.curve)>.14 then bad[#bad+1]=c.label..": "..x.." gives "..v end end local k=0 for _ in pairs(seen) do k=k+1 end if k<3 then bad[#bad+1]=c.label.." does not turn" end '
                'else local st=E.steps(t,0,m.p) if not st or #st<2 then bad[#bad+1]=c.label..": no steps" else if (#st==2)~=(c.kind=="switch") then bad[#bad+1]=c.label.." has "..#st.." steps" end for i,q in ipairs(st) do E.pick(t,c,q.v) if E.step_at(st,t,m.f,m.p)~=i then bad[#bad+1]=c.label..": step "..q.text.." gives "..E.shown(t,c) end end E.pick(t,c,st[1].v) end end o[#o+1]=c.label end end '
                'return b.source.."\\t"..n.."\\t"..table.concat(bad,"; ").."\\t"..shown()'
            ).split("\t")
            T.check(
                have[k] + ": the prepared layout",
                q[0] == "prepared" and q[1] == n and q[2] == "",
                f"{q[0]} {q[1]}/{n} {q[2]}",
            )
            print("   ", q[3][:400])


def test_engine(T):
    r = lab(ini={"undomaxmem": 100})
    ck = T.check
    with r:
        L = lambda c, t=30: r.lua(LUA + c, timeout=t)
        r.lua(f'E=dofile("{ENGINE}")')
        name = lambda: L("return tostring(r.Undo_CanUndo2(0))")
        undo = lambda: (L("r.Undo_DoUndo2(0)"), time.sleep(0.1))
        redo = lambda: (L("r.Undo_DoRedo2(0)"), time.sleep(0.1))
        eq = lambda what, a, b: ck(what, a == b, f"{a!r} instead of {b!r}")
        L(
            'r.InsertTrackAtIndex(0,true) local t=T(1) for _,n in ipairs{"ReaComp","ReaSynth","ReaEQ","JS: Volume Adjustment","ReaTune"} do r.TrackFX_AddByName(t,n,false,-1) end r.Undo_OnStateChangeEx2(0,"scene",-1,-1)'
        )
        time.sleep(0.7)
        # layouts: the instrument first, prepared and automatic ones, looking changes nothing
        eq(
            "the layouts",
            re.sub(r" \(dep.*?\)", "", L("return shown()")),
            "[ReaSynth prepared ok] Oscillator: Square,Saw,Triangle,Pulse Width Envelope: Attack,Decay,Sustain,Release Output: Portamento,Volume [ReaComp prepared ok] Compressor: Threshold,Ratio,Attack,Release Detector: Knee,RMS Size,Auto Release(switch),Auto Gain(switch) Output: Dry,Wet [ReaEQ prepared ok] Low Shelf: Frequency,Gain Bell 1: Frequency,Gain Bell 2: Frequency,Gain High Shelf: Frequency,Gain Output: Volume [Volume Adjustment automatic ok] Controls: Adjustment (dB),Max Volume (dB) [ReaTune automatic ok]",
        )
        eq(
            "an empty track has none, a track that is gone neither",
            L(
                'r.InsertTrackAtIndex(1,true) local t=T(2) local a=#E.layout(t).blocks r.DeleteTrack(t) return a.." "..#E.layout(t).blocks.." "..#E.layout(nil).blocks'
            ),
            "0 0 0",
        )
        n = name()
        before = L("return r.GetProjectStateChangeCount(0)")
        L(
            "for i=1,5 do local l=lay() E.sign(T(1),l) for _,b in ipairs(l.blocks) do for _,g in ipairs(b.groups) do for _,c in ipairs(g) do E.get(T(1),c) E.shown(T(1),c) E.kind(T(1),c.main.f,c.main.p) E.line(T(1),c) E.normal(T(1),c) end end end E.compare_state(T(1),l) end"
        )
        time.sleep(0.8)
        ck(
            "looking changes nothing",
            name() == n and L("return r.GetProjectStateChangeCount(0)") == before,
            (name(), before),
        )
        eq(
            "ReaEQ: only the bands that are on",
            L(
                'local f for _,b in ipairs(E.chain(T(1))) do if b.key=="reaeq" then f=b end end local l=lay() local a=E.sign(T(1),l) r.TrackFX_SetNamedConfigParm(T(1),f.fx,"BANDENABLED4","1") r.TrackFX_SetNamedConfigParm(T(1),f.fx,"BANDENABLED1","0") local s=shown():match("%[ReaEQ.-%] (.-) %[") local b=E.sign(T(1),l) r.TrackFX_SetNamedConfigParm(T(1),f.fx,"BANDENABLED4","0") r.TrackFX_SetNamedConfigParm(T(1),f.fx,"BANDENABLED1","1") return tostring(a~=b).." "..s'
            ),
            "true Low Shelf: Frequency,Gain Bell 2: Frequency,Gain High Shelf: Frequency,Gain High Pass: Frequency,Bandwidth Output: Volume",
        )
        # turning
        eq(
            "a turn is one step with its name",
            L('return tostring(E.jump(T(1),ctl("Threshold"),.25))') + " " + name(),
            "true ReaPertino: Threshold",
        )
        time.sleep(0.8)
        eq("... and REAPER adds none", name(), "ReaPertino: Threshold")
        eq(
            "the same value again is none",
            L('return tostring(E.jump(T(1),ctl("Threshold"),.25))'),
            "false",
        )
        undo()
        eq(
            "undo brings it back",
            L('return ("%.3f"):format(E.get(T(1),ctl("Threshold")))') + " " + name(),
            "0.500 " + n,
        )
        redo()
        eq("redo too", L('return ("%.3f"):format(E.get(T(1),ctl("Threshold")))'), "0.250")
        eq(
            "the curve: half way is an eighth",
            L(
                'local c=ctl("Ratio") E.jump(T(1),c,.5) return ("%.4f %.3f "):format(E.raw(T(1),c.main),E.get(T(1),c))..E.shown(T(1),c)'
            ),
            "0.1250 0.500 13.4 :1",
        )
        eq(
            "normal values",
            L(
                'local o={} for _,n in ipairs{"Threshold","Ratio","Wet"} do local c=ctl(n) E.jump(T(1),c,E.normal(T(1),c)) o[#o+1]=E.shown(T(1),c) end return table.concat(o,", ")'
            ),
            "+0.0 dB, 4.00 :1, +0.0 dB",
        )
        eq(
            "a switch",
            L(
                'local c=ctl("Auto Gain") local o={} local s=E.steps(T(1),c.main.f.fx,c.main.p) for i=1,2 do E.pick(T(1),c,s[2].v) o[#o+1]=E.step_at(s,T(1),c.main.f,c.main.p) E.pick(T(1),c,s[1].v) o[#o+1]=E.step_at(s,T(1),c.main.f,c.main.p) end return table.concat(o," ")'
            ),
            "2 1 2 1",
        )
        eq(
            "a parameter is found by its ident, then by its name and which one of that name",
            L(
                'local a,b=r.TrackFX_GetParamIdent,r.TrackFX_GetParamName local I,N={[0]="0:77","1:88","2:99","3:_x"},{[0]="Gain","Gain","Old","Tone"} r.TrackFX_GetParamIdent=function(_,_,p) return true,I[p] end r.TrackFX_GetParamName=function(_,_,p) return true,N[p] end local f={fx=0,guid="fake",count=4} local o={} for _,m in ipairs{{"7:88","Gain",1},{"7:77","Gain",2},{"0:99","New name",1},{"0:11","Gain",2},{"3:22","Tone",1},{"1:55","Gone",1}} do o[#o+1]=tostring((E.find(T(1),f,{ident=m[1],name=m[2],nth=m[3]}))) end r.TrackFX_GetParamIdent,r.TrackFX_GetParamName=a,b return table.concat(o," ")'
            ),
            "1 0 2 1 3 nil",
        )
        # typing
        for label, typed, want in (
            ("Threshold", "-12", "-12.0 dB"),
            ("Threshold", "-inf", "-inf dB"),
            ("Attack", "50 ms", "50.0 ms"),
            ("Release", "1.5 s", "1500 ms"),
            ("Ratio", "4", "4.00 :1"),
            ("Low Cut", "2 khz", "2000 Hz"),
            ("Knee", "3,5", "3.5 dB"),
            ("Threshold", "loud", None),
        ):
            if label == "Low Cut":
                continue
            q = L(
                f'local c for i=1,2 do local d,b=ctl("{label}",i) if d and b.key=="reacomp" then c=d end end local v=E.value_of(T(1),c.main.f.fx,c.main.p,"{typed}") return v and E.text(T(1),c.main.f.fx,c.main.p,v) or "nil"'
            )
            eq(f"typed {typed} for {label}", q, want or "nil")
        eq(
            "texts are shortened, not changed",
            L(
                'return table.concat({E.tidy("6000.0009766"),E.tidy("0.000499534 secs"),E.tidy("80.000000 %"),E.tidy("-0.0000000"),E.tidy("-7.00 semitones"),E.tidy("0.0899194 secs"),E.tidy(" 1.95312ms"),E.tidy("OP 1.2345 x"),E.tidy("+3.00001 dB"),E.tidy("-0.00 dB")},"|")'
            ),
            "6000|0.0005 secs|80 %|0|-7.00 semitones|0.09 secs|1.95ms|OP 1.23 x|+3 dB|0.00 dB",
        )
        # own layouts
        e = lambda code: L(
            'local c,b=ctl("Threshold") local ok=E.edit(T(1),b,function(gs) '
            + code
            + ' end) r.Undo_OnStateChangeEx2(0,"edit",-1,-1) return tostring(ok)'
        )
        eq(
            "a new name",
            e('E.at(gs,c).label=[[Loud % ; " < > |ü]]')
            + " "
            + L('local c,b=ctl([[Loud % ; " < > |ü]]) return b.source.." "..c.main.name'),
            "true own Threshold",
        )
        eq(
            "the same again changes nothing",
            L(
                'local c,b=ctl("Ratio") return tostring(E.edit(T(1),b,function(gs) E.at(gs,c).label="Ratio" end))'
            ),
            "false",
        )
        undo()
        eq("undo: prepared again", L('local c,b=ctl("Threshold") return b.source'), "prepared")
        redo()
        eq("redo: own", L("return lay().blocks[2].source"), "own")
        eq(
            "range and backwards",
            L(
                'local c,b=ctl("Ratio") E.edit(T(1),b,function(gs) local d=E.at(gs,c) d.curve=1 d.maps[1].lo,d.maps[1].hi=.6,.2 end) c=ctl("Ratio") local o={} for _,x in ipairs{0,.25,1} do E.set(T(1),c,x) o[#o+1]=("%.3f=%.3f"):format(E.raw(T(1),c.main),E.get(T(1),c)) end r.TrackFX_SetParamNormalized(T(1),0,1,.9) o[#o+1]=("%.3f"):format(E.get(T(1),c)) return table.concat(o," ")'
            ),
            "0.600=0.000 0.500=0.250 0.200=1.000 0.000",
        )
        eq(
            "two parameters on one, one of another plug-in",
            L(
                'local c,b=ctl("Ratio") local f for _,q in ipairs(lay().blocks) do if q.key=="reasynth" then f=q.f end end E.assign(T(1),c,2,f,5) c=ctl("Ratio") E.set(T(1),c,.3) return ("%d %.3f %.3f"):format(#c.maps,E.raw(T(1),c.maps[1]),r.TrackFX_GetParamNormalized(T(1),1,5))'
            ),
            "2 0.480 0.300",
        )
        eq(
            "a new control",
            L(
                'local c,b=ctl("Ratio") E.add_control(T(1),b,b.f,14) return shown():match("My Controls: [%w ]+")'
            ),
            "My Controls: Knee ",
        )
        own = L(
            'r.Undo_OnStateChangeEx2(0,"own",-1,-1) return shown():match("%[ReaComp.-%]%s.-%[")'
        )
        eq(
            "moved to the end: still its own",
            L(
                'r.TrackFX_CopyToTrack(T(1),0,T(1),4,true) local c=ctl("Ratio") return " "..c.main.f.fx.." "..#c.maps'
            )[-4:],
            " 4 2",
        )
        eq(
            "Duplicate Track takes it along",
            L(
                'r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40062,0) local c,b=ctl("Ratio",1,2) return b.source.." "..#c.maps.." "..tostring(c.maps[2].p)..tostring(b.guid~=lay(1).blocks[2].guid)'
            ),
            "own 2 5true",
        )
        eq(
            "... and is independent",
            L(
                'local c,b=ctl("Ratio",1,2) E.edit(T(2),b,function(gs) E.at(gs,c).label="Other" end) return tostring(ctl("Ratio",1,1)~=nil)..tostring(ctl("Other",1,1)==nil)..tostring(ctl("Other",1,2)~=nil)'
            ),
            "truetruetrue",
        )
        eq(
            "two of a kind keep their own",
            L(
                'local t=T(2) r.TrackFX_AddByName(t,"ReaComp",false,-1) r.TrackFX_CopyToTrack(t,r.TrackFX_GetCount(t)-1,t,0,true) local o={} for _,b in ipairs(lay(2).blocks) do if b.key=="reacomp" then o[#o+1]=b.fx..b.source end end return table.concat(o," ")'
            ),
            "0own 5prepared" if False else "0prepared 5own",
        )
        eq(
            "two with layouts of their own: a copy of the track has each at its place, going back with one leaves the other",
            L(
                'r.InsertTrackAtIndex(2,true) local t=T(3) r.TrackFX_AddByName(t,"ReaGate",false,-1) r.TrackFX_AddByName(t,"ReaGate",false,-1) for i,n in ipairs{"One","Two"} do local b=lay(3).blocks[i] E.edit(t,b,function(gs) gs[1][1].label=n end) end r.SetOnlyTrackSelected(t) r.Main_OnCommand(40062,0) local o={} for _,b in ipairs(lay(4).blocks) do o[#o+1]=b.groups[1][1].label end E.reset(T(4),lay(4).blocks[1]) for _,b in ipairs(lay(4).blocks) do o[#o+1]=b.groups[1][1].label end r.SetOnlyTrackSelected(T(4)) r.Main_OnCommand(40062,0) for _,b in ipairs(lay(5).blocks) do o[#o+1]=b.groups[1][1].label end for i=5,3,-1 do r.DeleteTrack(T(i)) end return table.concat(o," ")'
            ),
            "One Two Threshold Two Threshold Two",
        )
        eq(
            "moved to another track: the layout is found",
            L(
                "r.InsertTrackAtIndex(2,true) r.TrackFX_CopyToTrack(T(1),4,T(3),0,true) return lay(3).blocks[1].source"
            ),
            "own",
        )
        L("r.TrackFX_CopyToTrack(T(3),0,T(1),4,true)")
        p = r.dir + "/s.rpp"
        eq(
            "saved and opened again",
            L(
                f'local a=shown() r.Main_SaveProjectEx(0,"{p}",0) r.Main_openProject("noprompt:{p}") return tostring(a==shown())..select(2,ctl("Ratio")).source'
            ),
            "trueown",
        )
        # before 7.78 the output has another id each time a project is opened
        q = r.dir + "/m.rpp"
        eq(
            "... also those of the output",
            L(
                f'local m=r.GetMasterTrack(0) local n=r.TrackFX_AddByName(m,"ReaGate",false,-1) E.edit(m,E.layout(m).blocks[1],function(gs) gs[1][1].label="Mine" end) r.Main_SaveProjectEx(0,"{q}",0) r.Main_openProject("noprompt:{q}") m=r.GetMasterTrack(0) local b=E.layout(m).blocks[1] local a=b.source..b.groups[1][1].label r.TrackFX_Delete(m,0) return a'
            ),
            "ownMine",
        )
        eq(
            "back to the prepared one",
            L(
                'local c,b=ctl("Ratio") local a=E.reset(T(1),b) c,b=ctl("Ratio") return tostring(a)..b.source..tostring(E.own_text(T(1))=="")..tostring(E.reset(T(1),b))'
            ),
            "truepreparedtruefalse",
        )
        # damaged and foreign texts
        for bad in (
            "",
            "1;",
            "2;F 'a",
            "1;F",
            "1;C x;M y;G",
            "1;F 'a 'reacomp 1;G 'T;C 'L zzz nan;M 'q 'q x nan inf",
            "1;F 'a 'reacomp 1;G;C;M;;;;",
            "1;F 'a 'reacomp 1;G 'T;C '%ZZ%4 - 1 ';M '0:_Threshold 'Threshold 1 -5 7 9",
        ):
            q = L(
                f'r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart",[==[{bad}]==],true) local l=lay() E.sign(T(1),l) for _,b in ipairs(l.blocks) do for _,g in ipairs(b.groups) do for _,c in ipairs(g) do E.get(T(1),c) E.shown(T(1),c) end end end return #l.blocks'
            )
            eq("damaged text " + bad[:30], q, "5")
        L('r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart","",true)')
        # numbers and lengths that nobody writes
        G = 'local g for _,b in ipairs(E.chain(T(1))) do if b.key=="reacomp" then g=b.guid end end g=g:gsub("[^%w._-]",function(c) return ("%%%02X"):format(c:byte()) end) '
        eq(
            "numbers without an end are left out, and the layout can be edited",
            L(
                G
                + """local o={} for _,w in ipairs{"1e999","-1e999","1e300","0","2.9"} do r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart","1;F '"..g.." 'reacomp "..w..";G 'T;C 'Loud knob "..w.." ';M '0:_Threshold 'Threshold "..w.." 0 1 .5",true)
local c,b=ctl("Loud") o[#o+1]=tostring(E.edit(T(1),b,function(gs) E.at(gs,c).label="Q" end))..tostring(ctl("Q")~=nil) end return table.concat(o," ")"""
            ),
            " ".join(["truetrue"] * 5),
        )
        eq(
            "forty thousand controls are not read",
            L(
                G
                + """local s="1;F '"..g.." 'reacomp;G 'T"..(";C '"..("x"):rep(400).." knob 1 '"..(";M '0:_Threshold 'Threshold 1 0 1 .5"):rep(9)):rep(40000) r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart",s,true)
local t0=r.time_precise() local L=lay() local d=r.time_precise()-t0 local b for _,q in ipairs(L.blocks) do if q.key=="reacomp" then b=q end end local n,m,w=0,0,0 for _,g in ipairs(b.groups) do n=n+#g for _,c in ipairs(g) do m=math.max(m,#c.maps) w=math.max(w,#c.label) end end return b.source..(d<.5 and " quick " or " slow "..d).." "..n.." "..m.." "..w"""
            ),
            "own quick  64 8 300",
        )
        L('r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart","",true)')
        # standards
        q = L(
            'local c,b=ctl("Threshold") E.edit(T(1),b,function(gs) E.at(gs,c).label="Std" table.remove(gs,3) end) c,b=ctl("Std") local a,why=E.save_standard(b) E.reset(T(1),b) c,b=ctl("Std") return tostring(a)..tostring(why).." "..b.source.." "..tostring(ctl("Std")~=nil).." "..tostring(ctl("Std",1,2)~=nil)'
        )
        eq("a standard for all projects", q, "truenil standard true true")
        eq(
            "the file is whole, nothing else is left",
            str(sorted(os.listdir(r.dir + "/Data/ReaPertinoSmartControls"))),
            "['reacomp.txt']",
        )
        open(r.dir + "/Data/ReaPertinoSmartControls/reacomp.txt", "w").write(
            "1;F ' 'reacomp 1;\nG 'X"
        )
        eq(
            "a damaged file counts as none",
            L(
                'r.SetExtState("ReaPertinoLive","SmartStandards","x",false) return select(2,ctl("Threshold")).source'
            ),
            "prepared",
        )
        eq(
            "and goes away",
            L(
                'local a=E.remove_standard("reacomp") return tostring(a)..select(2,ctl("Threshold")).source'
            ),
            "trueprepared",
        )
        # states, containers, missing plug-ins
        eq(
            "bypassed, offline",
            L(
                'r.TrackFX_SetEnabled(T(1),4,false) r.TrackFX_SetOffline(T(1),0,true) local o={} for _,b in ipairs(lay().blocks) do local n=0 for _,g in ipairs(b.groups) do n=n+#g end o[#o+1]=b.state..n end local c=ctl("Square") o[#o+1]=tostring(E.get(T(1),c))..tostring(E.set(T(1),c,.4))..tostring(E.jump(T(1),c,.4)) r.TrackFX_SetEnabled(T(1),4,true) r.TrackFX_SetOffline(T(1),0,false) return table.concat(o," ")'
            ),
            "offline10 ok9 ok2 ok0 bypassed10 nilfalsefalse",
        )
        eq(
            "in a container",
            L(
                'local t=T(1) local k=r.TrackFX_AddByName(t,"Container",false,-1) local n=r.TrackFX_GetCount(t) r.TrackFX_CopyToTrack(t,4,t,0x2000000+(n+1)+k+1,true) local o={} for _,b in ipairs(lay().blocks) do o[#o+1]=b.key:sub(1,16) end local c=ctl("Threshold") local z=c and E.jump(t,c,.2) return table.concat(o," ").." "..tostring(z).." "..(c and ("%.2f"):format(E.get(t,c)) or "")'
            ),
            "reasynth reaeq volumeadjustment reatune container reacomp true 0.20",
        )
        # what is learned
        eq(
            "learn hears the next touch, also of the same parameter",
            L(
                "local t=T(1) r.TrackFX_SetParamNormalized(t,0,2,.1) local s=E.listen() local a=E.heard(s) r.TrackFX_SetParamNormalized(t,0,2,.15) local _,f,p=E.heard(s) r.TrackFX_SetParamNormalized(t,1,3,.3) local _,g,q=E.heard(s) return tostring(a)..f..p..g..q"
            ),
            "nil0213",
        )
        time.sleep(0.8)
        # compare
        q = L(
            'local t=T(1) local l=lay() local a=E.compare_state(t,l) local x=E.raw(t,ctl("Square").main) E.jump(t,ctl("Square"),.77) l=lay() local b=E.compare_state(t,l) E.compare(t,l) local c,v=E.compare_state(t,l),E.raw(t,ctl("Square").main) E.compare(t,l) local d,w=E.compare_state(t,l),E.raw(t,ctl("Square").main) return table.concat({b,c,tostring(math.abs(v-x)<1e-6),d,("%.2f"):format(w)}," ")'
        )
        eq("compare: to the old sound and back", q, "edited before true edited 0.77")
        eq("... each is one step", name(), "ReaPertino: Compare: with the changes")
        undo()
        eq(
            "... undo goes to the old sound",
            L('return ("%.2f"):format(E.raw(T(1),ctl("Square").main))') != "0.77",
            True,
        )
        eq(
            "another preset: nothing to compare any more",
            L(
                'E=dofile("'
                + ENGINE
                + '") local t=T(1) r.TrackFX_SetParamNormalized(t,0,ctl("Square").main.p,.4) E.jump(t,ctl("Square"),.6) local a=E.compare_state(t,lay()) for p=0,r.TrackFX_GetNumParams(t,0)-4 do if p~=ctl("Square").main.p then r.TrackFX_SetParamNormalized(t,0,p,.33) end end local b=E.compare_state(t,lay()) return a.."/"..b.."/"..tostring(E.compare(t,lay()))'
            ),
            "edited//false",
        )
        # changes of several knobs, with the old sound in between and another track
        comp = lambda c: L(
            'local t=T(1) local function j(n,v) return tostring(E.jump(t,ctl(n),v)) end local function st() return E.compare_state(t,lay()) end local function at() return ("%.2f/%.2f/%.2f"):format(E.raw(t,ctl("Square").main),E.raw(t,ctl("Saw").main),E.raw(t,ctl("Triangle").main)) end local function cmp() E.compare(t,lay()) return st().." "..at() end '
            + c
        )
        eq(
            "compare: the old sound",
            comp(
                'for _,n in ipairs{"Square","Saw","Triangle"} do j(n,.1) end E=dofile("'
                + ENGINE
                + '") j("Square",.7) return cmp()'
            ),
            "before 0.10/0.10/0.10",
        )
        eq(
            "another knob is turned meanwhile: the first change can still be brought back",
            comp('j("Saw",.8) local a=st() return a.." "..cmp().." "..cmp()'),
            "edited before 0.10/0.10/0.10 edited 0.70/0.80/0.10",
        )
        eq(
            "... also after work on another track",
            comp(
                'cmp() r.InsertTrackAtIndex(1,true) r.TrackFX_AddByName(T(2),"ReaSynth",false,-1) E.jump(T(2),ctl("Square",1,2),.9) local a=E.compare_state(T(2),lay(2)) r.DeleteTrack(T(2)) return a.." "..st().." "..cmp()'
            ),
            "edited before edited 0.70/0.80/0.10",
        )
        eq(
            "... and a knob turned again has its new value",
            comp('cmp() j("Square",.4) cmp() return cmp()'),
            "edited 0.40/0.80/0.10",
        )
        # a line that decides
        L('local t=T(1) E.toggle_line(t,ctl("Triangle")) r.Undo_OnStateChangeEx2(0,"line",-1,-1)')
        for mode, want in ((0, "Trim"), (1, "Read"), (2, "nil"), (4, "nil")):
            eq(
                f"a line, mode {mode}: is the knob held",
                L(
                    f'r.SetTrackAutomationMode(T(1),{mode}) return tostring(E.held(T(1),ctl("Triangle")))..tostring(E.held(T(1),ctl("Saw")))'
                ),
                want + "nil",
            )
        L('r.SetTrackAutomationMode(T(1),0) r.Undo_OnStateChangeEx2(0,"mode",-1,-1)')
        n = name()
        eq(
            "... it does not move and makes no step",
            L('return tostring(E.jump(T(1),ctl("Triangle"),.9))') + name(),
            "false" + n,
        )
        time.sleep(0.7)
        eq("... REAPER makes none either", name(), n)
        eq(
            "a line that is off holds nothing",
            L(
                'r.GetSetEnvelopeInfo_String(E.line(T(1),ctl("Triangle")),"ACTIVE","0",true) return tostring(E.held(T(1),ctl("Triangle")))'
            ),
            "nil",
        )
        # master
        eq(
            "the master",
            L(
                'local m=T(0) r.TrackFX_AddByName(m,"ReaComp",false,-1) local c,b=ctl("Ratio",1,0) E.edit(m,b,function(gs) E.at(gs,c).label="M" end) return lay(0).blocks[1].source..tostring(E.jump(m,ctl("M",1,0),.4))'
            ),
            "owntrue",
        )
        # automation: touch writes, one step of REAPER, the control follows afterwards
        L(
            'local t=T(1) for i=r.TrackFX_GetCount(t)-1,1,-1 do r.TrackFX_Delete(t,i) end r.CreateNewMIDIItemInProj(t,0,30) r.SetTrackAutomationMode(t,2) r.GetSetMediaTrackInfo_String(t,"P_NAME","Auto",true) r.Undo_OnStateChangeEx2(0,"before",-1,-1) r.SetEditCurPos(0,false,false) r.OnPlayButton()'
        )
        time.sleep(0.6)
        for i in range(12):
            L(f'E.set(T(1),ctl("Saw"),{0.2 + i * 0.05})')
            time.sleep(0.06)
        L('local c=ctl("Saw") E.release(T(1),c) E.step(T(1),"x")')
        time.sleep(1.2)
        L("r.OnStopButton()")
        time.sleep(0.6)
        q = L('local e=E.line(T(1),ctl("Saw")) return e and r.CountEnvelopePoints(e) or 0')
        ck("touch wrote points", int(q) > 5, q)
        ck("... one step, made by REAPER", name().startswith("Edit FX parameter"), name())
        undo()
        eq("... and no other below it", name(), "before")
        redo()
        L("r.SetTrackAutomationMode(T(1),1) r.SetEditCurPos(0,false,false) r.OnPlayButton()")
        v = set()
        for _ in range(12):
            time.sleep(0.12)
            v.add(L('return ("%.2f"):format(E.get(T(1),ctl("Saw")))'))
        L("r.OnStopButton()")
        ck("the control follows the line", len(v) > 4, v)
        undo()
        undo()
        eq("undo takes the line away", L('return tostring(E.line(T(1),ctl("Saw")))'), "nil")
        eq(
            "show and hide the line",
            L(
                'local c=ctl("Saw") E.toggle_line(T(1),c) local e=E.line(T(1),c) local a=E.line_shown(e) E.toggle_line(T(1),c) e=E.line(T(1),c) return tostring(a)..tostring(e and E.line_shown(e))'
            ),
            "truefalse",
        )
        # cost: a layout and its signature
        q = L(
            'local t=T(1) for _,n in ipairs{"ReaEQ","ReaComp","ReaXcomp","ReaDelay"} do r.TrackFX_AddByName(t,n,false,-1) end local l=lay() local a=r.time_precise() for i=1,50 do E.sign(t,l) end local b=r.time_precise() for i=1,20 do E.layout(t) end return ("%.3f %.3f"):format((b-a)/50*1000,(r.time_precise()-b)/20*1000)'
        ).split()
        print("    signature", q[0], "ms, layout", q[1], "ms")
        ck("cheap", float(q[0]) < 2 and float(q[1]) < 20, q)
        # REAPER before 7.74 takes the place of a control for its value when it writes the text,
        # also where 0 dB is not in the middle of the values
        OLD = (
            'reapertino_compat=nil local real,now=r.TrackFX_FormatParamValueNormalized,r.GetAppVersion r.TrackFX_FormatParamValueNormalized=function(t,fx,p,v) local _,lo,hi=r.TrackFX_GetParam(t,fx,p) return r.TrackFX_FormatParamValue(t,fx,p,lo+(hi-lo)*v,"") end %s local ok,q=pcall(function() local F=dofile("'
            + ENGINE
            + '") local t=T(1) %s end) r.TrackFX_FormatParamValueNormalized,r.GetAppVersion=real,now reapertino_compat=nil if not ok then error(q) end return q'
        )
        FEEL = 'local f for _,b in ipairs(F.chain(t)) do if b.key=="reaeq" then f=b break end end local b=F.bands(t,f) local e=F.response(t,f,64) local top=0 for _,d in ipairs(e) do top=math.max(top,math.abs(d)) end return ("%.1f %.1f %.1f %.3f"):format(b[1].db,b.db,top,F.value_of(t,f.fx,1,"0 dB"))'
        old = 'r.GetAppVersion=function() return "7.73/macOS-arm64" end'
        new = 'r.GetAppVersion=function() return "7.86/macOS-arm64" end'
        eq("ReaEQ is flat in an older REAPER", L(OLD % (old, FEEL)), "0.0 0.0 0.0 0.500")
        ck(
            "... and would not be without our correction",
            L(OLD % (new, FEEL)).startswith("6.0 6.0"),
            L(OLD % (new, FEEL)),
        )
        eq(
            "... every text is the one of a new REAPER",
            L(
                OLD
                % (
                    old,
                    'local n,o=0,{} for fx=0,r.TrackFX_GetCount(t)-1 do for p=0,r.TrackFX_GetNumParams(t,fx)-1 do for i=0,20 do local a,ok,b=F.text(t,fx,p,i/20),real(t,fx,p,i/20,"") b=ok and b~="" and E.tidy(b) or a n=n+1 if a~=b and #o<8 then o[#o+1]=fx.."/"..p.."/"..i..": "..a.." for "..b end end end end return (n>500 and "many" or n).." "..table.concat(o,", ")',
                )
            ),
            "many ",
        )


# places in the window at 1920x1080 with a dock of 398 pixels, scene() on the track: columns of the
# knobs, lines of the two rows, and what is in the bar above
SQUARE, SAW, ATTACK, DECAY, THRESH, RATIO, KNEE, RMS, TIME = (
    386,
    472,
    587,
    673,
    917,
    1003,
    1119,
    1206,
    1450,
)
ONE, TWO = 864, 964
BAR = 702
INSPECTOR, TRACK, MASTER, ARROWS, COMPARE, CONTROLS, EQ, WINDOW, CHAIN = (
    257,
    316,
    390,
    436,
    489,
    1038,
    1114,
    1864,
    1898,
)
LEARN_SIGN = (280, 702)  # the line in front of what Learn says, orange for a warning
INSERT_EQ = (1077, 914)  # in the view "eq" of a strip without one
# the panel is as wide as the window
WINDOW += STRIP
CHAIN += STRIP


def scene(r, more=""):
    r.lua(
        LUA
        + f'E=dofile("{ENGINE}") r.InsertTrackAtIndex(0,true) r.InsertTrackAtIndex(1,true) local t=T(1) r.GetSetMediaTrackInfo_String(t,"P_NAME","Lead",true) for _,n in ipairs{{"ReaSynth","ReaComp","ReaDelay"}} do r.TrackFX_AddByName(t,n,false,-1) end r.SetOnlyTrackSelected(t) '
        + more
        + ' r.Undo_OnStateChangeEx2(0,"scene",-1,-1)',
        timeout=60,
    )
    time.sleep(0.8)


def twice(k, x, y):
    """a double-click that is one for sure. What is typed after one that came too late are commands for REAPER, and X puts the mixer over the panel"""
    for _ in range(8):
        if panel_double(k, x, y):
            return
        k.press("escape")
        time.sleep(0.6)
    raise RuntimeError("the machine is too slow for a double-click")


def panel_lab(variant="dark13", **k):
    r = installed(variant=variant, ini={"dockheight": 398}, **k)
    return r


def start(r, key="y", more=""):
    r.close_about()
    scene(r, more)
    k = Keys(r.d, r)
    k.move(1500, 2)
    r.xkey("focus:REAPER v7")
    k.opens("smart") or k.press(key)
    time.sleep(1)
    k.move(1500, 300)
    return k


def test_panel(T):
    """turning, typing, menus, learn and mapping with a real mouse and keyboard"""
    r = panel_lab()
    ck = T.check
    with r:
        k = start(r)
        L = lambda c, t=30: r.lua(LUA + c, timeout=t)
        sl = time.sleep
        name = lambda: L("return tostring(r.Undo_CanUndo2(0))")
        val = lambda label, n=1, i=1: float(
            L(f'local c=ctl("{label}",{n},{i}) return ("%.4f"):format(E.raw(T({i}),c.main))')
        )
        near = lambda what, a, b, e=0.02: ck(what, abs(a - b) <= e, f"{a} instead of {b}")
        # pictures to look at
        keep = lambda n: (
            r.shot(os.environ["SMART_SHOTS"] + "/t_" + n + ".png")
            if os.environ.get("SMART_SHOTS")
            else None
        )

        def drag(x, y, x2, y2, mods=(), hold=0):
            k.move(x, y)
            sl(0.25)
            [k.raw(MOD[m], 1) for m in mods]
            sl(0.1)
            k.seen()
            k.button(1, 1)
            sl(0.12)
            k.seen()
            for i in range(1, 11):
                k.move(x + (x2 - x) * i / 10, y + (y2 - y) * i / 10)
                sl(0.03)
            k.seen()
            sl(hold)
            k.button(1, 0)
            sl(0.12)
            k.seen()
            [k.raw(MOD[m], 0) for m in mods]
            sl(0.1)

        first = name()
        ck("showing it changes nothing", first.startswith("Add FX"), first)
        ck(
            "not even the state of the project",
            L(
                'return r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart","",false) and "y" or "n"'
            )
            == "n",
        )
        # turning
        drag(THRESH, ONE, THRESH, ONE - 45, hold=1.2)
        near("drag up turns up", val("Threshold"), 0.75)
        sl(0.9)
        ck(
            "one step with a name, also after a long hold",
            name() == "ReaPertino: Threshold",
            name(),
        )
        L("r.Undo_DoUndo2(0)")
        sl(0.3)
        ck(
            "undo takes the whole drag back",
            name() == first and abs(val("Threshold") - 0.5) < 1e-3,
            (name(), val("Threshold")),
        )
        L("r.Undo_DoRedo2(0)")
        sl(0.3)
        near("redo", val("Threshold"), 0.75)
        drag(THRESH, ONE, THRESH, ONE + 90, ("shift",))
        near("Shift: a tenth", val("Threshold"), 0.70, 0.006)
        drag(THRESH, ONE, THRESH, ONE - 90, ("cmd",))
        near("Ctrl: a tenth", val("Threshold"), 0.75, 0.006)
        n = name()
        v = val("Threshold")
        k.click(THRESH, ONE)
        sl(0.8)
        ck("a click changes nothing", val("Threshold") == v and name() == n)
        k.move(THRESH, ONE)
        sl(0.2)
        k.button(1, 1)
        sl(0.15)
        [(k.move(THRESH, ONE - y), sl(0.04)) for y in (10, 30, 40, 30, 10, 0)]
        sl(0.1)
        k.button(1, 0)
        sl(1)
        ck(
            "out and back: no step of ours",
            val("Threshold") == v and L("return tostring(r.Undo_CanRedo2(0))") == "nil",
            (v, val("Threshold"), name()),
        )
        k.click(THRESH, ONE, ("alt",))
        near("Alt-click: the default", val("Threshold"), 0.5, 0.001)
        # the wheel
        k.move(KNEE, ONE)
        sl(0.3)
        for _ in range(5):
            k.button(4, 1)
            k.button(4, 0)
            sl(0.08)
        sl(0.9)
        v = val("Knee")
        ck("the wheel turns up", 0.05 < v < 0.2, v)
        ck("... in one step", name() == "ReaPertino: Knee", name())
        L("r.Undo_DoUndo2(0)")
        sl(0.3)
        ck("... that goes back at once", val("Knee") == 0, val("Knee"))
        # a switch
        k.click(KNEE, TWO)
        ck("a switch goes on", val("Auto Release") == 1, val("Auto Release"))
        ck("... one step", name() == "ReaPertino: Auto Release", name())
        k.click(KNEE, TWO)
        ck("... and off", val("Auto Release") == 0)
        # typing
        twice(k, THRESH, ONE)
        k.press("minus")
        [k.press(c) for c in "12"]
        k.press("enter")
        sl(0.3)
        T.until(
            "a typed value",
            lambda: L('return E.shown(T(1),(ctl("Threshold")))') == "-12.0 dB",
            lambda: L('return E.shown(T(1),(ctl("Threshold")))'),
        )
        n = name()
        twice(k, THRESH, ONE)
        [k.press(c) for c in "xyz"]
        k.press("enter")
        sl(0.3)
        ck(
            "nonsense changes nothing",
            name() == n and L('return E.shown(T(1),(ctl("Threshold")))') == "-12.0 dB",
        )
        twice(k, THRESH, ONE)
        k.press("5")
        k.press("escape")
        ck("Escape leaves it", L('return E.shown(T(1),(ctl("Threshold")))') == "-12.0 dB")
        # rename in place, with a key that is a command elsewhere
        twice(k, RATIO, 821)
        [k.press(c) for c in "mix"]
        k.press("enter")
        T.until(
            "a new name by double-click", lambda: L('return tostring(ctl("mix")~=nil)') == "true"
        )
        ck("... one step", name() == "ReaPertino: Rename control Ratio", name())
        ck(
            "no key got through",
            L('return tostring(r.GetMediaTrackInfo_Value(T(1),"B_MUTE"))') == "0.0",
        )
        L("r.Undo_DoUndo2(0)")
        sl(0.5)
        # keys that are not used go to REAPER
        k.click(1700, 1040)
        k.press("m")
        T.until(
            "M mutes the track",
            lambda: L('return r.GetMediaTrackInfo_Value(T(1),"B_MUTE")') == "1.0",
        )
        k.press("m")
        # compare
        k.click(COMPARE, BAR)
        near("Compare: the old sound", val("Threshold"), 0.5, 0.001)
        ck("... one step", name().startswith("ReaPertino: Compare"), name())
        k.click(COMPARE, BAR)
        T.until("... and back", lambda: L('return E.shown(T(1),(ctl("Threshold")))') == "-12.0 dB")
        # changes from outside, other tracks
        r.shot(r.dir + "/a.png")
        L('r.TrackFX_SetParamNormalized(T(1),0,ctl("Square").main.p,.9)')
        sl(0.5)
        r.shot(r.dir + "/b.png")
        T.check(
            "a change in the plug-in shows",
            changed(r.dir + "/a.png", r.dir + "/b.png", (355, 835, 418, 900)),
        )
        sl(0.6)
        L("r.SetOnlyTrackSelected(T(2))")
        sl(0.6)
        r.shot(r.dir + "/c.png")
        T.check(
            "another track, without plug-ins",
            changed(r.dir + "/b.png", r.dir + "/c.png", (355, 835, 418, 900)),
        )
        L("r.SetOnlyTrackSelected(T(1))")
        sl(0.6)
        # master
        L('r.TrackFX_AddByName(T(0),"ReaLimit",false,-1)')
        sl(0.5)
        k.click(MASTER, BAR)
        sl(0.5)
        keep("m")
        n = val("Threshold", 1, 0)
        drag(1025, 857, 1025, 857 + 40)
        sl(0.2)
        ck(
            "the knobs of the master",
            val("Threshold", 1, 0) != n or val("Ceiling", 1, 0) != 1,
            (n, val("Threshold", 1, 0), val("Ceiling", 1, 0)),
        )
        k.click(TRACK, BAR)
        sl(0.4)
        ck("the master is a step too", name().startswith("ReaPertino: "), name())
        # two parameters on one, learn
        # Threshold of ReaComp, Learn
        k.click(INSPECTOR, BAR)
        sl(0.4)
        k.click(1134, ONE)
        sl(0.2)
        k.click(499, 800)
        sl(0.4)
        L("r.TrackFX_SetParamNormalized(T(1),2,4,.31)")
        sl(0.6)
        T.until(
            "Learn: the control turns what was moved",
            lambda: L(
                'local _,b=ctl("Knee") local c=b.groups[1][1] return b.source.." "..c.main.name.." "..c.main.f.key'
            ).startswith("own "),
            lambda: L('local _,b=ctl("Knee") return b.source'),
        )
        q = L('local _,b=ctl("Knee") local c=b.groups[1][1] return c.main.f.key.." "..c.main.p')
        ck("... the right one", q == "readelay 4", q)
        ck("... with its step", name().startswith("ReaPertino: Assign "), name())
        k.click(499, 800)
        sl(0.3)
        n = name()
        L("r.TrackFX_SetParamNormalized(T(1),2,5,.61)")
        sl(1)
        ck(
            "Learn again ends it",
            not name().startswith("ReaPertino: Assign") or name() == n,
            name(),
        )
        L("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0)")
        sl(0.6)
        # choosing from the list
        k.click(1134, ONE)
        sl(0.2)
        k.click(330, 828)
        sl(0.6)
        keep("l")
        [k.press(c) for c in "knee"]
        sl(0.3)
        keep("k")
        k.press("enter")
        sl(0.5)
        T.until(
            "a parameter chosen from the list",
            lambda: (
                L(
                    'local n=0 for _,b in ipairs(lay().blocks) do if b.key=="reacomp" then for _,g in ipairs(b.groups) do for _,c in ipairs(g) do if c.main.name=="Knee" then n=n+1 end end end end end return n'
                )
                == "2"
            ),
            lambda: L("return shown()"),
        )
        # invert, range
        k.click(326, 889)
        sl(0.4)
        q = L(
            'for _,b in ipairs(lay().blocks) do if b.key=="reacomp" then local m=b.groups[1][1].main return m.lo.." "..m.hi end end'
        )
        ck("Invert", q in ("1 0", "1.0 0.0"), q)
        ck("... one step", name().startswith("ReaPertino: Invert"), name())
        k.click(326, 889)
        sl(0.4)
        drag(360, 859, 360, 814)
        sl(0.3)
        q = L(
            'for _,b in ipairs(lay().blocks) do if b.key=="reacomp" then local m=b.groups[1][1].main return ("%.2f"):format(m.lo) end end'
        )
        ck("a range by dragging", q == "0.25", q)
        ck("... one step", name().startswith("ReaPertino: Range"), name())
        # the equalizer
        k.click(INSPECTOR, BAR)
        k.click(EQ, BAR)
        sl(0.4)
        keep("q")
        k.click(1077, 914)
        sl(1.2)
        T.until(
            "ReaEQ from the button",
            lambda: "ReaEQ" in L("return shown()"),
            lambda: L("return shown()"),
        )
        q = L(
            'local o={} for _,b in ipairs(E.chain(T(1))) do o[#o+1]=b.fx..b.key end return table.concat(o," ")'
        )
        ck("... after the instrument", q == "0reasynth 1reaeq 2reacomp 3readelay", q)
        x = lambda f: 257 + __import__("math").log(f / 20) / __import__("math").log(1000) * 1615
        eq = lambda p: L(
            f'local s=select(2,r.TrackFX_FormatParamValueNormalized(T(1),1,{p},r.TrackFX_GetParamNormalized(T(1),1,{p}),"")) return s'
        )
        r.shot(r.dir + "/e.png")
        before = [eq(3), eq(4)]
        drag(round(x(300)), 848, round(x(300)) + 162, 798)
        sl(0.7)
        ck(
            "a point of the curve is dragged",
            eq(3) != before[0] and float(eq(4).split()[0]) > 4,
            (before, eq(3), eq(4)),
        )
        ck("... both in one step", name() == "ReaPertino: EQ Bell", name())
        L("r.Undo_DoUndo2(0)")
        sl(0.3)
        ck("... undone together", [eq(3), eq(4)] == before, (eq(3), eq(4), before))
        # the FX chain, as the button in the control bar did before
        k.click(CHAIN, BAR)
        T.until("the FX chain opens", lambda: L("return r.TrackFX_GetChainVisible(T(1))") != "-1")
        r.xkey("focus:REAPER v7")
        k.click(CHAIN, BAR)
        T.until("... and closes", lambda: L("return r.TrackFX_GetChainVisible(T(1))") == "-1")


def test_more(T):
    """menus, learning new knobs, scrolling, another strip, numbers of the equalizer, the standard for all projects"""
    from PIL import Image

    r = panel_lab()
    ck = T.check
    with r:
        k = start(
            r,
            more='r.TrackFX_AddByName(t,"ReaEQ",false,-1) r.TrackFX_AddByName(t,"ReaGate",false,-1) r.TrackFX_SetNamedConfigParm(t,3,"renamed_name","A plug-in with quite a long name | & <x>") local b=T(2) r.GetSetMediaTrackInfo_String(b,"P_NAME","Space",true) r.TrackFX_AddByName(b,"ReaVerbate",false,-1) r.CreateTrackSend(t,b)',
        )
        L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        sl = time.sleep
        keep = lambda n: (
            r.shot(os.environ["SMART_SHOTS"] + "/t_" + n + ".png")
            if os.environ.get("SMART_SHOTS")
            else None
        )
        name = lambda: L("return tostring(r.Undo_CanUndo2(0))")
        grab = lambda n: r.shot(r.dir + "/" + n + ".png")

        def menu(x, y, *keys):  # opens a menu and goes through it with the keyboard
            k.move(x, y)
            sl(0.25)
            k.button(1, 1)
            sl(0.15)
            k.button(1, 0)
            sl(0.7)
            for q in keys:
                k.press(q, seen=False)
                sl(0.12)
            sl(0.5)

        menu(290, 774, "down", "down", "down", "enter")
        ck(
            "the menu of a plug-in: Bypass",
            L("return tostring(r.TrackFX_GetEnabled(T(1),0))") == "false"
            and name() == "ReaPertino: Bypass ReaSynth",
            name(),
        )
        k.click(255, 774)
        sl(0.4)
        ck(
            "its switch turns it on again",
            L("return tostring(r.TrackFX_GetEnabled(T(1),0))") == "true",
        )
        # scrolling beside the knobs
        # first away from the switch, whose tooltip would be in the picture
        k.move(900, 1040)
        sl(1)
        grab("a")
        n = name()
        for _ in range(4):
            k.button(5, 1)
            k.button(5, 0)
            sl(0.05)
        sl(0.4)
        grab("b")
        ck(
            "the wheel beside the knobs scrolls",
            changed(r.dir + "/a.png", r.dir + "/b.png", (240, 790, 1900, 1010)) and name() == n,
        )
        keep("scrolled")
        for _ in range(12):
            k.button(4, 1)
            k.button(4, 0)
            sl(0.05)
        sl(0.4)
        grab("c")
        ck("... and back", not changed(r.dir + "/a.png", r.dir + "/c.png", (240, 790, 1900, 1010)))
        # learning new knobs from the menu of a plug-in
        menu(290, 774, *(["down"] * 6), "enter")
        L('r.TrackFX_SetParamNormalized(T(1),0,ctl("Decay").main.p,.4)')
        sl(0.9)
        keep("learn")
        ck(
            "Learn says that a knob is there already",
            L("return lay().blocks[1].source") == "prepared",
        )
        L("r.TrackFX_SetParamNormalized(T(1),1,6,.3)")
        T.until(
            "... and makes one for another parameter",
            lambda: "My Controls:" in L("return shown()"),
            lambda: L("return shown()"),
        )
        ck("... in one step", name().startswith("ReaPertino: Add control"), name())
        keep("learn2")
        k.click(1826, BAR)
        sl(0.3)
        L("r.TrackFX_SetParamNormalized(T(1),1,7,.3)")
        sl(0.6)
        ck(
            "Done ends it",
            L(
                'local n=0 for _,g in ipairs(lay().blocks[2].groups) do if g.title=="My Controls" then n=n+#g end end return n'
            )
            == "1"
            and not name().startswith("ReaPertino: Add"),
            (name(), L("return shown()")),
        )
        L("r.Undo_DoUndo2(0)")
        sl(0.4)
        L("r.Undo_DoUndo2(0)")
        sl(0.6)
        # Learn, when the plug-in has as many controls as it can have
        full = 'local b=lay().blocks[2] local n=0 for _,g in ipairs(b.def) do n=n+#g end return n.." "..select(2,r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart","",false))'
        before = L(
            'return select(2,r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart","",false))'
        )
        L(
            "for i=1,40 do local b=lay().blocks[2] if not E.add_control(T(1),b,b.f,0) then break end end"
        )
        sl(0.8)
        menu(290, 774, *(["down"] * 6), "enter")
        n = L(full)
        L("r.TrackFX_SetParamNormalized(T(1),1,6,.4)")
        sl(0.9)
        keep("learnfull")
        grab("full")
        with Image.open(r.dir + "/full.png") as picture:
            sign = picture.convert("RGB").getpixel(LEARN_SIGN)
        ck(
            "Learn warns when there is no room for another control",
            n.startswith("32 ") and L(full) == n and sign[0] > sign[2] + 60,
            (n[:3], sign),
        )
        k.click(1826, BAR)
        L(f'r.GetSetMediaTrackInfo_String(T(1),"P_EXT:reapertino_smart",[==[{before}]==],true)')
        sl(0.8)
        # the strip behind the track
        k.click(436, 702)
        sl(0.3)
        k.press("down", seen=False)
        sl(0.1)
        k.press("enter", seen=False)
        sl(0.8)
        keep("send")
        n = L('local c=ctl("Room Size",1,2) return E.raw(T(2),c.main)')
        k.move(1000, 900)
        r.xkey("focus:REAPER v7")
        grab("d")
        ck(
            "the send target instead of the master",
            changed(r.dir + "/c.png", r.dir + "/d.png", (280, 690, 460, 714)) and name() != "x",
        )
        k.click(TRACK, BAR)
        sl(0.4)
        # numbers of the equalizer
        k.click(EQ, BAR)
        sl(0.4)
        keep("eq")
        q = lambda p: L(
            f'return select(2,r.TrackFX_FormatParamValueNormalized(T(1),3,{p},r.TrackFX_GetParamNormalized(T(1),3,{p}),""))'
        )
        twice(k, 852, 1015)
        [k.press(c) for c in "440"]
        k.press("enter")
        sl(0.5)
        ck("a frequency is typed", q(3).startswith("440"), q(3))
        ck("... one step", name() == "ReaPertino: Bell Frequency", name())
        k.move(852, 1015)
        sl(0.2)
        k.button(1, 1)
        sl(0.1)
        [(k.move(852, 1015 - d), sl(0.04)) for d in (5, 10, 20)]
        k.button(1, 0)
        sl(0.4)
        ck("... and dragged", not q(3).startswith("440"), q(3))
        k.click(CONTROLS, BAR)
        sl(0.3)
        # the standard for all projects, by the menu: a file of its own, another track with this
        # plug-in has it at once; then away with it
        import glob

        std = lambda: [
            os.path.basename(f)
            for f in glob.glob(r.dir + "/**/ReaPertinoSmartControls/*", recursive=True)
        ]
        L(
            'r.Undo_BeginBlock2(0) E.edit(T(1),lay().blocks[1],function(gs) gs[1][1].label="Mine" end) r.Undo_EndBlock2(0,"mine",-1)'
        )
        sl(0.8)
        n = name()
        menu(290, 774, *(["down"] * 7), "enter")
        keep("standard")
        ck(
            "Save as Standard writes one file, and the track follows it in one step",
            std() == ["reasynth.txt"]
            and name() == "ReaPertino: Use the standard controls of ReaSynth",
            (std(), name()),
        )
        L("r.Undo_DoUndo2(0)")
        sl(0.3)
        ck(
            "... undone: its own controls again",
            name() == n and "[ReaSynth own" in L("return shown()"),
            name(),
        )
        L("r.Undo_DoRedo2(0)")
        sl(0.3)
        ck(
            "... another track with this plug-in has it",
            L(
                'local t=T(3) or (function() r.InsertTrackAtIndex(2,true) return T(3) end)() r.TrackFX_AddByName(t,"ReaSynth",false,-1) E.standards=nil return lay(3).blocks[1].groups[1][1].label'
            )
            == "Mine",
            L("return shown(3)"),
        )
        # a container and a plug-in that is not here
        L("""local t=T(1) while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end r.TrackFX_AddByName(t,"Container",false,-1) r.TrackFX_AddByName(t,"ReaComp",false,-1) r.TrackFX_AddByName(t,"ReaGate",false,-1)
r.TrackFX_CopyToTrack(t,1,t,0x2000000+(r.TrackFX_GetCount(t)+1)+1,true) local _,c=r.GetTrackStateChunk(t,"",false) c=c:gsub('<VST "VST: ReaGate[^\\n]*','<VST "VST: Nope (Nobody)" nope.vst.so 0 "" 1919240001<56535472656761726561676174650000> ""') r.SetTrackStateChunk(t,c,false) r.SetOnlyTrackSelected(t)""")
        sl(1.2)
        keep("missing")
        n = L("return shown()")
        ck(
            "a container shows what is inside, a missing plug-in is named so",
            "[ReaComp prepared ok]" in n and "Nope" in n and "missing" in n,
            n,
        )
        # JSFX: REAPER cuts off the decimals for the name of a value, the slider takes the nearest one
        n = L(
            "r.InsertTrackAtIndex(1,true) local t,o,n=T(2),{},0 "
            'for i,name in ipairs{"arpeggiator","chord_trigger","transposer","velocity"} do '
            'r.TrackFX_AddByName(t,"JS:ReaPertino/reapertino_"..name..".jsfx",false,-1) '
            "for p=0,r.TrackFX_GetNumParams(t,i-1)-4 do local s=E.steps(t,i-1,p) if s and #s>2 then "
            "for at,x in ipairs(s) do n=n+1 r.TrackFX_SetParamNormalized(t,i-1,p,x.v) "
            'local _,now=r.TrackFX_GetFormattedParamValue(t,i-1,p,"") '
            'if now~=x.raw or E.step_at(s,t,{fx=i-1,key="",state="ok"},p)~=at then o[#o+1]=x.raw.." -> "..now end '
            'end end end end r.DeleteTrack(t) return (n>100 and "many" or n).." "..table.concat(o,", ")'
        )
        ck("MIDI effects: every entry of a menu sets what it is called", n == "many ", n[:300])
        # a new equalizer stands behind the MIDI effects, also without an instrument
        L(
            'local t=T(1) while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end r.SetMediaTrackInfo_Value(t,"I_RECINPUT",4096+63*32) for _,n in ipairs{"JS:ReaPertino/reapertino_arpeggiator.jsfx","ReaComp"} do r.TrackFX_AddByName(t,n,false,-1) end r.SetOnlyTrackSelected(t)'
        )
        sl(1.2)
        k.click(EQ, BAR)
        sl(0.8)
        k.click(*INSERT_EQ)
        sl(1)
        n = L(
            'local o={} for i=0,r.TrackFX_GetCount(T(1))-1 do o[#o+1]=select(2,r.TrackFX_GetFXName(T(1),i,"")):match("Arpeggiator") or select(2,r.TrackFX_GetFXName(T(1),i,"")):match("Rea%u%w+") end return table.concat(o," ")'
        )
        ck("Insert ReaEQ: behind the MIDI effects", n == "Arpeggiator ReaEQ ReaComp", n)
        # nothing of all this left a fault
        ck("no fault", "rror" not in r.windows(), r.windows())


def test_edges(T):
    """what can be in the way: automation, frozen, offline and missing plug-ins, tracks that go away, other projects, 60 tracks"""
    r = panel_lab()
    ck = T.check
    with r:
        k = start(r)
        L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        sl = time.sleep
        keep = lambda n: (
            r.shot(os.environ["SMART_SHOTS"] + "/t_" + n + ".png")
            if os.environ.get("SMART_SHOTS")
            else None
        )
        name = lambda: L("return tostring(r.Undo_CanUndo2(0))")
        val = lambda label, i=1: float(
            L(f'local c=ctl("{label}",1,{i}) return ("%.4f"):format(E.raw(T({i}),c.main))')
        )
        dirty = lambda: L("return r.IsProjectDirty(0)")
        fault = lambda: "error" in r.windows().lower()

        def hold(x, y, steps, wait=0.05):
            k.move(x, y)
            sl(0.25)
            k.seen()
            k.button(1, 1)
            sl(0.12)
            k.seen()
            for d in steps:
                k.move(x, y + d)
                sl(wait)
            k.seen()

        # automation in touch: the drag writes a line, one step, the sign appears, the knob follows
        L(
            'r.CreateNewMIDIItemInProj(T(1),0,60) r.SetTrackAutomationMode(T(1),2) r.Undo_OnStateChangeEx2(0,"item",-1,-1) r.OnPlayButton()'
        )
        sl(0.5)
        hold(THRESH, ONE, range(-2, -62, -3), 0.07)
        k.button(1, 0)
        k.seen()
        sl(1.3)
        n = name()
        L("r.OnStopButton()")
        sl(0.8)
        q = L('local e=E.line(T(1),ctl("Threshold")) return e and r.CountEnvelopePoints(e) or 0')
        ck("touch: the drag is written", int(q) > 4, q)
        ck("... in one step", name() == n and n.startswith("Edit FX"), (n, name()))
        keep("auto")
        L("r.SetTrackAutomationMode(T(1),1) r.SetEditCurPos(0,false,false) r.OnPlayButton()")
        sl(0.5)
        r.shot(r.dir + "/a.png")
        sl(0.8)
        r.shot(r.dir + "/b.png")
        L("r.OnStopButton()")
        ck(
            "the knob follows the line",
            changed(r.dir + "/a.png", r.dir + "/b.png", (885, 835, 950, 895)),
        )
        L("r.SetTrackAutomationMode(T(1),0)")
        sl(0.6)
        # states
        L("r.TrackFX_SetEnabled(T(1),1,false)")
        sl(0.7)
        v = val("Ratio")
        hold(RATIO, ONE, (-10, -30))
        k.button(1, 0)
        k.seen()
        sl(0.2)
        ck("a bypassed plug-in can be turned", val("Ratio") != v)
        k.click(872, 774)
        sl(0.5)
        ck("its switch turns it on", L("return tostring(r.TrackFX_GetEnabled(T(1),1))") == "true")
        ck("... one step", name().startswith("ReaPertino: Bypass"), name())
        L("r.TrackFX_SetOffline(T(1),1,true)")
        sl(0.9)
        keep("offline")
        n = name()
        hold(THRESH, ONE, (-10, -30))
        k.button(1, 0)
        k.seen()
        sl(0.3)
        ck("offline: nothing turns, nothing breaks", name() == n and not fault(), name())
        L("r.TrackFX_SetOffline(T(1),1,false)")
        sl(0.9)
        # the track goes away while a knob is held
        L("r.SetOnlyTrackSelected(T(1)) r.InsertTrackAtIndex(2,true)")
        sl(0.6)
        hold(THRESH, ONE, (-10, -20))
        L('r.Undo_BeginBlock2(0) r.DeleteTrack(T(1)) r.Undo_EndBlock2(0,"del",-1)')
        sl(0.3)
        k.move(THRESH, ONE - 60)
        sl(0.2)
        k.button(1, 0)
        sl(0.6)
        ck(
            "the track is deleted while a knob is held",
            not fault() and L("return r.CountTracks(0)") == "2",
        )
        keep("none")
        L("r.Undo_DoUndo2(0)")
        sl(0.6)
        L("r.SetOnlyTrackSelected(T(1))")
        sl(0.6)
        v = val("Ratio")
        hold(RATIO, ONE, (-10, -30))
        k.button(1, 0)
        k.seen()
        sl(0.2)
        ck("after undo the knobs work again", val("Ratio") != v, L("return shown()"))
        hold(THRESH, ONE, (-10, -20))
        L('r.Undo_BeginBlock2(0) r.TrackFX_Delete(T(1),1) r.Undo_EndBlock2(0,"del",-1)')
        sl(0.2)
        k.move(THRESH, ONE - 60)
        sl(0.2)
        k.button(1, 0)
        sl(0.6)
        ck(
            "the plug-in is deleted while its knob is held",
            not fault() and L("return r.TrackFX_GetCount(T(1))") == "2",
        )
        L("r.Undo_DoUndo2(0)")
        sl(0.6)
        # frozen
        L(
            f'r.CreateNewMIDIItemInProj(T(1),0,1) r.Main_SaveProjectEx(0,"{r.dir}/p.rpp",0) r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(41223,0)',
            120,
        )
        sl(1.2)
        keep("frozen")
        n = name()
        k.click(THRESH, ONE)
        k.click(WINDOW, BAR)
        ck("a frozen track: a message, no fault", name() == n and not fault())
        L("r.Main_OnCommand(41644,0)", 120)
        sl(1)
        ck("unfrozen: the knobs are back", L("return #lay().blocks") == "3", L("return shown()"))
        # another project
        L("r.Main_OnCommand(40859,0)")
        sl(0.8)
        ck("an empty project tab", not fault())
        keep("empty")
        n = L("return r.GetProjectStateChangeCount(0)")
        k.move(900, 900)
        sl(1)
        ck(
            "... nothing is written there",
            L("return r.GetProjectStateChangeCount(0)") == n and dirty() == "0.0" or dirty() == "0",
            dirty(),
        )
        L("r.SelectProjectInstance((r.EnumProjects(0)))")
        sl(0.8)
        ck("back in the first project", L("return #lay().blocks") == "3")
        # 60 tracks with four plug-ins each: what the open panel costs at rest
        L(
            'for i=1,58 do r.InsertTrackAtIndex(r.CountTracks(0),false) local t=T(r.CountTracks(0)) for _,n in ipairs{"ReaEQ","ReaComp","ReaDelay","ReaXcomp"} do r.TrackFX_AddByName(t,n,false,-1) end end r.SetOnlyTrackSelected(T(1)) r.TrackList_AdjustWindows(false)',
            120,
        )
        sl(3)

        # the thread of the windows and scripts only, the sound has its own
        def load(s=8):
            f = lambda: sum(
                map(
                    int,
                    open(f"/proc/{r.pid}/task/{r.pid}/stat")
                    .read()
                    .rsplit(")", 1)[1]
                    .split()[11:13],
                )
            )
            a = f()
            sl(s)
            return (f() - a) / s

        k.move(1500, 300)
        a = load()
        k.click(1500, 200)
        k.press("y")
        sl(1)
        b = load()
        print(
            f"    REAPER at rest: {a:.1f} % of a processor with Smart Controls, {b:.1f} % without"
        )
        ck("the open panel costs little", a - b < 4, (a, b))


def test_hold(T):
    """a knob or a point of the equalizer is held while automation is written, and the panel loses it: the line behind that moment must stay as it was"""
    r = panel_lab()
    ck = T.check
    with r:
        k = start(
            r,
            more='r.TrackFX_AddByName(t,"ReaEQ",false,-1) r.TrackFX_AddByName(T(2),"ReaComp",false,-1) r.CreateNewMIDIItemInProj(t,0,60)',
        )
        L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        sl = time.sleep
        PT = round(257 + __import__("math").log(15) / __import__("math").log(1000) * 1615)

        def way_key():
            r.xkey("focus:REAPER v7")
            k.press("down", seen=False)

        def panel():
            r.xkey("focus:REAPER v7")
            k.press("y", seen=False)

        WINDOW_OF = 'local function look(h,n) while h and n<400 do if select(2,r.BR_Win32_GetWindowText(h)):find("Smart Controls") and r.BR_Win32_GetWindow(h,5)==nil then return h end local c=r.BR_Win32_GetWindow(h,5) if c then local f=look(c,n+1) if f then return f end end h=r.BR_Win32_GetWindow(h,2) n=n+1 end end local h=look(r.BR_Win32_GetWindow(r.GetMainHwnd(),0),0) '
        ways = [
            ("nothing happens", None, None),
            ("another track by script", lambda: L("r.SetOnlyTrackSelected(T(2))"), None),
            ("another track by key", way_key, None),
            ("no track", lambda: L("r.Main_OnCommand(40297,0)"), None),
            ("the panel is closed with its key", panel, panel),
            (
                "the panel is closed with its tab",
                lambda: L(WINDOW_OF + 'assert(h,"no window") r.BR_Win32_SendMessage(h,16,0,0)'),
                panel,
            ),
            (
                "another panel covers it",
                lambda: L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_STEPS"),0)'),
                lambda: L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_STEPS"),0)'),
            ),
            ("another project tab", lambda: L("r.Main_OnCommand(40859,0)"), None),
            (
                "the plug-in moves to another track",
                lambda: L("r.TrackFX_CopyToTrack(T(1),FX,T(2),0,true)"),
                lambda: L("r.TrackFX_CopyToTrack(T(2),0,T(1),FX,true)"),
            ),
            (
                "its place in the chain changes",
                lambda: L("r.TrackFX_CopyToTrack(T(1),FX,T(1),0,true)"),
                lambda: L("r.TrackFX_CopyToTrack(T(1),0,T(1),FX,true)"),
            ),
        ]
        for what, x, y, fx, p, mid in (
            ("Threshold", 834, ONE, 1, 'ctl("Threshold").main.p', 0.5),
            ("EQ point", PT, 848, 3, "4", 0.25),
        ):
            if what != "Threshold":
                k.click(EQ, BAR)
                sl(0.4)
            # 0.5 is the middle for the knob, 0 dB for the point; the line of the point says 0.25
            # for that
            for way, do, back in ways:
                L(
                    f'FX={fx} P={p} local t=T(1) r.SetTrackAutomationMode(t,0) r.SetOnlyTrackSelected(t) r.TrackFX_SetParamNormalized(t,FX,P,.5) r.TrackFX_EndParamEdit(t,FX,P) local e=r.GetFXEnvelope(t,FX,P,true) r.DeleteEnvelopePointRange(e,-1,999) local _,lo,hi=r.TrackFX_GetParam(t,FX,P) LO,HI=lo,hi for i=0,160 do r.InsertEnvelopePoint(e,i/8,lo+(hi-lo)*(i%2==0 and {mid} or {mid}+.004),0,0,false,true) end r.Envelope_SortPoints(e) r.SetTrackAutomationMode(t,2) r.Undo_OnStateChangeEx2(0,"line",-1,-1) r.SetEditCurPos(0,false,false) GUID=r.TrackFX_GetFXGUID(t,FX) r.OnPlayButton()'
                )
                sl(0.7)
                k.move(x, y)
                sl(0.2)
                k.button(1, 1)
                sl(0.15)
                for i in range(1, 9):
                    k.move(x, y - 6 * i)
                    sl(0.03)
                sl(0.15)
                if do:
                    do()
                sl(0.5)
                lost = (
                    float(L("return r.GetPlayPosition2Ex(0)")) + 0.35
                    if way != "another project tab"
                    else 2.2
                )
                if way == "nothing happens":
                    k.button(1, 0)
                    sl(0.1)
                    lost = float(L("return r.GetPlayPosition2Ex(0)")) + 0.35
                else:
                    for i in range(9, 14):
                        k.move(x, y - 6 * i)
                        sl(0.03)
                sl(1.6)
                # the new, empty one is closed by its own command
                if way == "another project tab":
                    L("r.Main_OnCommand(40860,0)")
                    sl(0.2)
                end = float(L("local p=r.GetPlayPosition2Ex(0) r.OnStopButton() return p"))
                k.button(1, 0)
                sl(0.5)
                q = L(
                    f'for i=0,r.CountTracks(0) do for fx=0,r.TrackFX_GetCount(T(i))-1 do if r.TrackFX_GetFXGUID(T(i),fx)==GUID then local e=r.GetFXEnvelope(T(i),fx,P,false) local w,u=0,0 for t=.2,{end}-.1,.02 do local _,v=r.Envelope_Evaluate(e,t,44100,1) local d=math.abs((v-LO)/(HI-LO)-{mid}) if t<{lost} then w=math.max(w,d) else u=math.max(u,d) end end return ("%.2f %.2f"):format(w,u) end end end return "gone"'
                )
                ck(
                    f"{what}, {way}: only what was turned is written",
                    q != "gone"
                    and float(q.split()[0]) > 0.03
                    and float(q.split()[1]) < 0.02
                    and end > lost + 0.5,
                    (q, round(lost, 2), round(end, 2)),
                )
                if back:
                    back()
                    sl(0.9)
                # it starts with the knobs again
                if "closed" in way and what != "Threshold":
                    k.click(EQ, BAR)
                    sl(0.3)
                L("r.SetTrackAutomationMode(T(1),0) r.SetOnlyTrackSelected(T(1))")
                sl(0.4)
        ck("no error window", "error" not in r.windows().lower(), r.windows()[-300:])


def test_fine(T):
    """what a careful hand notices: knobs at their end, out and back, two equalizers, a point that moves in one direction only, Read, lists that belong to another track, Learn"""
    r = panel_lab()
    ck = T.check
    with r:
        k = start(
            r,
            more='r.TrackFX_AddByName(T(2),"ReaEQ",false,-1) r.TrackFX_AddByName(T(2),"ReaComp",false,-1) r.TrackFX_AddByName(T(2),"ReaEQ",false,-1) r.CreateNewMIDIItemInProj(t,0,60)',
        )
        L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        sl = time.sleep
        keep = lambda n: (
            r.shot(os.environ["SMART_SHOTS"] + "/t_" + n + ".png")
            if os.environ.get("SMART_SHOTS")
            else None
        )
        grab = lambda n: r.shot(r.dir + "/" + n + ".png")
        P = r.dir + "/"
        steps = lambda: L(
            'return tostring(r.Undo_CanUndo2(0)).." / "..tostring(r.Undo_CanRedo2(0))'
        )
        val = lambda n, i=1: float(L(f'local c=ctl("{n}",1,{i}) return E.raw(T({i}),c.main)'))

        def go(x, y, *to, wait=0.04):
            k.move(x, y)
            sl(0.25)
            k.seen()
            k.button(1, 1)
            sl(0.12)
            k.seen()
            for a, b in to:
                k.move(x + a, y + b)
                sl(wait)
            k.seen()
            k.button(1, 0)
            sl(0.1)
            k.seen()

        def fresh():
            L(
                'RR=(RR or .3)+.01 E.jump(T(1),ctl("Ratio"),RR) E.jump(T(1),ctl("Knee"),.4) r.Undo_DoUndo2(0)'
            )
            sl(0.7)
            return steps()

        n = fresh()
        ck("there is something to redo", n.endswith("/ ReaPertino: Knee"), n)
        go(SQUARE, ONE, (0, 5), (0, 30), (0, 60))
        sl(1.2)
        ck(
            "a knob at its end, dragged further: no step, Redo stays",
            steps() == n and val("Square") == 0,
            (n, steps()),
        )
        go(KNEE, ONE, (0, 0), (1, 0), (0, 0))
        sl(1.2)
        ck("a knob that is only touched: no step, Redo stays", steps() == n, (n, steps()))
        k.move(SQUARE, ONE)
        sl(0.3)
        for _ in range(4):
            k.button(5, 1)
            k.button(5, 0)
            sl(0.05)
        sl(1.2)
        ck("the wheel at the end: no step, Redo stays", steps() == n, (n, steps()))
        # the first touch of a parameter since the plug-in is there makes a step of REAPER's own in
        # any case, also in the plug-in's window
        L("r.TrackFX_SetParamNormalized(T(1),1,0,.52) r.TrackFX_EndParamEdit(T(1),1,0)")
        sl(0.8)
        n = fresh()
        v = val("Threshold")
        go(THRESH, ONE, (0, -10), (0, -30), (0, -10), (0, 0))
        sl(1.3)
        q = steps()
        ck(
            "out and back: the same value, no step, Redo stays",
            val("Threshold") == v and q == n,
            (v, val("Threshold"), n, q),
        )
        # beyond the range of the control
        L(
            'r.Undo_BeginBlock2(0) E.edit(T(1),lay().blocks[2],function(gs) local m=gs[1][1].maps[1] m.lo,m.hi=.2,.6 end) r.Undo_EndBlock2(0,"range",-1) r.TrackFX_SetParamNormalized(T(1),1,ctl("Threshold").main.p,.9)'
        )
        sl(1.2)
        go(THRESH, ONE, (0, -10), (0, -30))
        sl(0.3)
        ck(
            "beyond its range, pushed up: it does not fall",
            abs(val("Threshold") - 0.9) < 1e-6,
            val("Threshold"),
        )
        go(THRESH, ONE, (0, 20), (0, 60))
        sl(0.3)
        ck("... pulled down it comes back into it", 0.2 <= val("Threshold") < 0.6, val("Threshold"))
        # a line in Read decides
        L(
            'local c=ctl("Knee") local e=r.GetFXEnvelope(T(1),1,c.main.p,true) r.InsertEnvelopePoint(e,0,.4,0,0,false,true) r.InsertEnvelopePoint(e,9,.4,0,0,false,true) r.SetTrackAutomationMode(T(1),1) r.Undo_OnStateChangeEx2(0,"line",-1,-1) E.jump(T(1),ctl("Ratio"),.35) E.jump(T(1),ctl("Saw"),.4) r.Undo_DoUndo2(0)'
        )
        sl(1)
        n = steps()
        for what, do in (
            ("a drag", lambda: go(KNEE, ONE, (0, -10), (0, -40))),
            (
                "the wheel",
                lambda: (k.move(KNEE, ONE), sl(0.2), k.button(4, 1), k.button(4, 0), sl(0.3)),
            ),
            ("Alt-click", lambda: k.click(KNEE, ONE, ("alt",))),
        ):
            v = val("Knee")
            k.move(1500, 300)
            sl(0.3)
            grab("a")
            do()
            sl(1)
            grab("b")
            ck(
                f"Read, {what}: a message, no change, no step",
                val("Knee") == v
                and steps() == n
                and changed(P + "a.png", P + "b.png", (300, 1035, 900, 1060)),
                (v, val("Knee"), n, steps()),
            )
            if what == "a drag":
                keep("read")
            k.click(700, 1050)
            sl(0.3)
        L(
            'r.SetTrackAutomationMode(T(1),0) local e=E.line(T(1),ctl("Knee")) r.DeleteEnvelopePointRange(e,-1,99) r.Undo_OnStateChangeEx2(0,"no line",-1,-1)'
        )
        sl(0.5)
        # a list belongs to the track it was opened for
        k.click(INSPECTOR, BAR)
        sl(0.4)
        L("r.SetOnlyTrackSelected(T(2))")
        k.move(1500, 300)
        sl(1)
        grab("a")
        L("r.SetOnlyTrackSelected(T(1))")
        sl(0.7)
        k.click(1134, ONE)
        sl(0.2)
        k.click(330, 828)
        sl(0.6)
        grab("l")
        k.move(1500, 300)
        sl(0.3)
        L("r.SetOnlyTrackSelected(T(2))")
        sl(1)
        grab("b")
        ck(
            "another track: the list of parameters goes",
            changed(P + "a.png", P + "l.png", (240, 720, 540, 1060))
            and not changed(P + "a.png", P + "b.png", (240, 720, 1900, 1060)),
        )
        L("r.SetOnlyTrackSelected(T(1))")
        sl(0.7)
        # Learn: nothing moves
        k.click(INSPECTOR, BAR)
        k.move(1500, 300)
        sl(0.5)
        grab("a")
        k.click(INSPECTOR, BAR)
        sl(0.3)
        k.move(1500, 300)
        sl(0.3)
        grab("c")
        k.click(499, 800)
        k.move(1500, 300)
        sl(0.5)
        grab("b")
        ck(
            "Learn: every knob stays where it is",
            not changed(P + "c.png", P + "b.png", (540, 725, 1900, 1060)),
        )
        ck(
            "... the bar above says what to do",
            changed(P + "c.png", P + "b.png", (400, 690, 1000, 714)),
        )
        keep("learnbar")
        k.click(1826, BAR)
        k.move(1500, 300)
        sl(0.5)
        grab("b")
        ck("... Done ends it", not changed(P + "c.png", P + "b.png", (240, 690, 1900, 714)))
        k.click(INSPECTOR, BAR)
        # two equalizers
        L("r.SetOnlyTrackSelected(T(2))")
        sl(0.7)
        k.click(EQ, BAR)
        sl(0.4)
        keep("two")
        import math

        x = lambda f: round(257 + math.log(f / 20) / math.log(1000) * 1615)
        eq = lambda f, p: L(f'return ("%.9f"):format(r.TrackFX_GetParamNormalized(T(2),{f},{p}))')
        a = [eq(f, p) for f in (0, 2) for p in (3, 4)]
        k.click(1185, BAR)
        sl(0.5)
        keep("which")
        k.press("down", seen=False)
        sl(0.1)
        k.press("down", seen=False)
        sl(0.1)
        k.press("enter", seen=False)
        sl(0.6)
        go(x(300), 848, (0, -20), (0, -50))
        sl(0.3)
        b = [eq(f, p) for f in (0, 2) for p in (3, 4)]
        ck(
            "the second equalizer is chosen and turned, the first is left alone",
            a[:2] == b[:2] and a[3] != b[3],
            (a, b),
        )
        keep("second")
        # one direction leaves the other alone, also outside of the picture
        ck("up: the frequency stays to the last digit", a[2] == b[2], (a, b))
        for db in (-40, -24, -0.2, 5.7):
            L(
                f'r.TrackFX_SetParamNormalized(T(2),2,4,E.value_of(T(2),2,4,"{db} dB")) r.TrackFX_SetParamNormalized(T(2),2,3,E.value_of(T(2),2,3,"300 Hz"))'
            )
            sl(1)
            a = eq(2, 4)
            f = eq(2, 3)
            y = 848 - max(-18.8, min(18.8, db)) * 6
            go(x(300), round(y), (10, 1), (60, -1), (120, 1))
            sl(0.2)
            ck(
                f"a point at {db} dB moved to the side keeps its gain",
                eq(2, 4) == a and eq(2, 3) != f,
                (a, eq(2, 4), f, eq(2, 3)),
            )
        # a busy machine: every round takes 0.15 seconds. The two presses are 0.37 apart, the panel may see 0.45
        k.click(CONTROLS, BAR)
        L("r.SetOnlyTrackSelected(T(1))")
        sl(0.8)
        L(
            "HOG=true local function f() if HOG then local t=r.time_precise() while r.time_precise()-t<.12 do end r.defer(f) end end f()"
        )
        n = []
        for i in range(8):
            k.move(THRESH, ONE)
            sl(0.5 + i * 0.031)
            for _ in range(2):
                k.button(1, 1)
                sl(0.19)
                k.button(1, 0)
                sl(0.18)
            sl(0.5)
            k.press("minus")
            k.press(str(i + 1))
            k.press("enter")
            sl(0.6)
            n.append(L('return E.shown(T(1),(ctl("Threshold")))'))
        L("HOG=false")
        ck(
            "a double-click counts on a slow machine too",
            n == [f"-{i + 1}.0 dB" for i in range(8)],
            n,
        )
        ck("no fault", "rror" not in r.windows(), r.windows())


def test_look(T, variant="dark13", scale="1"):
    """names and values stand above the middle of their knob, nothing is cut off, the lines of the scale lit up to the value; scale 1, 1.5 or 2 on a screen that is larger by as much. Learn moves nothing, also in a low window"""
    from PIL import Image

    S = float(scale)
    px = lambda v: round(v * S)
    big = {"scale": S} if S != 1 else {}
    size = (px(1920), px(1080))
    ck = T.check
    light = lambda p, t: min(p) > t
    key = "y" if variant == "dark13" else "b"
    where = f"{variant} {scale}"
    r = installed(variant=variant, ini={"dockheight": px(398)}, size=size, **big)
    with r:
        k = start(r, key)
        k.move(5, px(300))
        time.sleep(0.8)
        r.shot(r.dir + "/a.png")
        im = Image.open(r.dir + "/a.png").convert("RGB")
        off = []
        cut = []
        ink = lambda box, t: [
            x
            for x in range(box[0], box[2])
            if any(light(im.getpixel((x, y)), t) for y in range(box[1], box[3]))
        ]
        for y in (ONE, TWO):
            for x in (SQUARE, SAW, ATTACK, DECAY, THRESH, RATIO, TIME, 1536, 1652, 1768):
                # Pulse Width and Decay are not heard with the start sound
                dim = (x, y) in ((SAW, TWO), (DECAY, ONE))
                for a, b, t in ((-50, -37, 120 if dim else 190), (30, 43, 105 if dim else 150)):
                    q = ink((px(x - 42), px(y + a), px(x + 43), px(y + b)), t)
                    if not q:
                        cut.append((x, y, a))
                        continue
                    if abs((q[0] + q[-1]) / 2 - x * S) > 1.6 * S:
                        off.append((x, y, a, (q[0] + q[-1]) / 2))
        ck(where + ": every knob has its name and its value", not cut, cut)
        ck(where + ": they stand in its middle", not off, off)
        # the lit lines: Square at 0 has one, Sustain half, High Cut at its end all of them (21).
        # Pulse Width is dim, none of its lines is lit
        import math

        def lit(x, y, dx=0, dy=0):
            near = lambda u, v: max(
                min(im.getpixel((int(u) + i, int(v) + j)))
                for i in range(-1, round(S))
                for j in range(-1, round(S))
            )
            return sum(
                max(
                    near(
                        x * S + dx + d * S * math.sin(math.radians(g)) + 0.5,
                        y * S + dy - d * S * math.cos(math.radians(g)) + 0.5,
                    )
                    for d in (27.5, 28.5, 29.5)
                )
                > (165 if variant == "dark13" else 185)
                for g in range(-150, 151, 15)
            )

        # REAPER's own parts do not grow exactly with the scale
        ox, oy = max(
            ((dx, dy) for dx in range(-3, 4) for dy in range(-3, 5)),
            key=lambda q: (lit(1652, TWO, *q), -abs(q[0]) - abs(q[1])),
        )
        a, b, c, d = (
            lit(SQUARE, ONE, ox, oy),
            lit(1652, TWO, ox, oy),
            lit(ATTACK, TWO, ox, oy),
            lit(SAW, TWO, ox, oy),
        )
        ck(
            where + ": the scale is lit up to the value",
            a <= 3 and b >= 17 and 8 <= c <= 13 and d <= 2,
            (a, b, c, d, ox, oy),
        )
        f = [
            max(
                min(min(im.getpixel((px(x) + i, px(y)))) for y in range(900, 950))
                for i in (-1, 0, 1, 2)
            )
            for x in (333, 535, 737, 865)
        ]
        ck(where + ": the frames are straight lines", min(f) > 110, f)
        learn_bar(ck, k, r, S, where)
    r = installed(variant=variant, ini={"dockheight": px(180)}, size=size, **big)
    with r:
        k = start(r, key)
        learn_bar(ck, k, r, S, where + ", low window")


def learn_bar(ck, k, r, S, where):
    """the inspector is open, Learn is switched on by the menu of the first plug-in: nothing below the bar may change"""
    px = lambda v: round(v * S)
    shot = lambda n: (k.move(5, px(300)), time.sleep(0.7), r.shot(r.dir + "/" + n + ".png"))
    top = px(BAR) if "low" not in where else px(BAR + 218)
    k.click(px(INSPECTOR), top)
    shot("i")
    k.click(px(499), top + px(98))
    shot("j")
    if os.environ.get("SMART_SHOTS"):
        r.shot(
            os.environ["SMART_SHOTS"]
            + "/t_learn_"
            + where.replace(" ", "_").replace(",", "")
            + ".png"
        )
    ck(
        where + ", Learn: no knob moves, none is covered",
        not changed(
            r.dir + "/i.png", r.dir + "/j.png", (px(545), top + px(20), px(1915), px(1058))
        ),
    )
    ck(
        where + ", Learn: the bar says what to do",
        changed(r.dir + "/i.png", r.dir + "/j.png", (px(280), top - px(12), px(900), top + px(12))),
    )


def changed(a, b, box):
    from PIL import Image, ImageChops

    return (
        ImageChops.difference(
            Image.open(a).convert("RGB").crop(box), Image.open(b).convert("RGB").crop(box)
        ).getbbox()
        is not None
    )


def test_samplers(T):
    """knobs that only have names when a sound is loaded, and names that change with the next one"""
    if not shutil.which("bwrap"):
        print("  bwrap is missing, real plug-ins are not started")
        return
    r = lab(ini={"undomaxmem": 100})
    walled(r)
    d = r.dir + "/snd"
    os.makedirs(d)
    open(d + "/a.wav", "wb").write(
        b"RIFF"
        + struct.pack("<I", 36 + 8820)
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, 1, 44100, 88200, 2, 16)
        + b"data"
        + struct.pack("<I", 8820)
        + bytes(8820)
    )
    open(d + "/one.sfz", "w").write(
        '<control> label_cc20=Brightness label_cc21=Room set_cc20=64 // label_cc22=Not this\n#define $WARM 23\n#include "more.sfz"\n<region> sample=a.wav key=60 cutoff=500 cutoff_oncc20=2400\n'
    )
    open(d + "/more.sfz", "w").write("label_cc$WARM=Warm Air\n")
    ds = lambda *n: (
        '<?xml version="1.0" encoding="UTF-8"?>\n<DecentSampler><ui width="812" height="375"><tab name="main">'
        + "".join(
            f'<labeled-knob x="{i * 90}" y="75" label="{q}" type="float" minValue="0" maxValue="1" value="0.5"><binding type="amp" level="instrument" position="0" parameter="AMP_VOLUME"/></labeled-knob>'
            for i, q in enumerate(n)
        )
        + '</tab></ui><groups><group><sample path="a.wav" rootNote="60" loNote="0" hiNote="127"/></group></groups></DecentSampler>'
    )
    open(d + "/one.dspreset", "w").write(ds("Bow", "Air"))
    open(d + "/two.dspreset", "w").write(ds("Hammer", "Lid", "Tone"))
    with r:
        L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        r.lua(
            f'E=dofile("{ENGINE}") SND=dofile("{ROOT}/scripts/reapertino_sounds.lua") reaper.InsertTrackAtIndex(0,true)'
        )
        for plug, kind, ext, sets in (
            ("sfizz", "sfz", "sfz", (("one", ("Controls: Brightness,Room,Warm Air",)),)),
            (
                "DecentSampler",
                "ds",
                "dspreset",
                (("one", ("Bow", "Air")), ("two", ("Hammer", "Lid", "Tone"))),
            ),
        ):
            if (
                L(
                    f'local t=T(1) while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end return r.TrackFX_AddByName(t,"{plug}",false,-1)'
                )
                != "0"
            ):
                print("  not installed, skipped:", plug)
                continue
            L("LAYOUT=lay() SIGN=E.sign(T(1),LAYOUT)")
            for n, names in sets:
                L(
                    f'local k=SND.KINDS.{kind} local e={{path="{d}/{n}.{ext}"}} local s,why=k.read(e) assert(s,why) assert(k.put(T(1),0,s,e))'
                )
                ok = wait(
                    lambda: L(
                        "local s=E.sign(T(1),LAYOUT) if s~=SIGN then LAYOUT=lay() SIGN=E.sign(T(1),LAYOUT) end return shown()"
                    ).count(names[0]),
                    8,
                    0.4,
                )
                q = L("return shown()")
                T.check(
                    f'{plug}: the knobs of the sound "{n}"',
                    ok and all(x in q for x in names) and "automatic" in q,
                    q,
                )
                print("   ", q)
                T.check("... the names of the last one are gone", n == "one" or "Bow" not in q, q)


# inside REAPER: the energy of a rendered file in 40 bands for every 2048 samples, middle and sides
PIC = r"""local function pic(f) local h=io.open(f,"rb") local d=h:read("a") h:close() local U=string.unpack local fm=d:find("fmt ",1,true) local ch,bits=U("<I2",d,fm+10),U("<I2",d,fm+22) local at,n=nil,0 local i=13
while i<#d-8 do local id,z=d:sub(i,i+3),U("<I4",d,i+4) if id=="data" then at,n=i+8,math.min(z,#d-i-7) break end i=i+8+z+z%2 end
local w=bits//8 local N,H=4096,2048 local fr=n//(w*ch) local E={} for b=0,40 do E[b]=math.max(b+2,math.floor(2*1024^(b/40))) end local out={}
for side=1,-1,-2 do for s=0,fr-N,H do local a=r.new_array(N) for k=0,N-1 do local p=at+(s+k)*w*ch local x=U("<i"..w,d,p) local y=ch>1 and U("<i"..w,d,p+w) or x a[k+1]=(x+side*y)/2^(bits-1)*(.5-.5*math.cos(2*math.pi*k/N)) end a.fft_real(N,true)
for b=0,39 do local e=0 for q=E[b],E[b+1]-1 do e=e+a[2*q+1]^2+a[2*q+2]^2 end out[#out+1]=("%.4g"):format(e+1e-9) end end end return table.concat(out," ") end """


class Ear:
    """a synth that plays two notes; render() -> its picture, Ear.diff(a,b) -> mean difference in dB of everything that can be heard"""

    def __init__(s, r):
        s.r = r
        s.L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        r.lua(f'E=dofile("{ENGINE}")')
        s.f = r.dir + "/ren/x.wav"
        s.L(
            f'for k,v in pairs{{RENDER_FILE="{r.dir}/ren",RENDER_PATTERN="x",RENDER_FORMAT="evaw"}} do r.GetSetProjectInfo_String(0,k,v,true) end for k,v in pairs{{RENDER_BOUNDSFLAG=0,RENDER_STARTPOS=0,RENDER_ENDPOS=2.6,RENDER_SETTINGS=0,RENDER_SRATE=44100,RENDER_CHANNELS=2,RENDER_ADDTOPROJ=0,RENDER_TAILFLAG=0}} do r.GetSetProjectInfo(0,k,v,true) end'
        )

    def new(s, plug):
        x = s.L(
            f'for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end r.InsertTrackAtIndex(0,true) local a=r.TrackFX_AddByName(T(1),"{plug}",false,-1) local k=r.GetActiveTake(r.CreateNewMIDIItemInProj(T(1),0,3)) local q=function(t) return r.MIDI_GetPPQPosFromProjTime(k,t) end r.MIDI_InsertNote(k,false,false,q(.05),q(1),0,48,100) r.MIDI_InsertNote(k,false,false,q(.9),q(1.7),0,60,70) return a'
        )
        time.sleep(1.2)
        return x == "0"

    def render(s, times=1):
        l = [s.one() for _ in range(times)]
        return [sum(q) / times for q in zip(*l)]

    def one(s):
        if os.path.exists(s.f):
            os.remove(s.f)
        s.L("r.Main_OnCommand(42230,0)")
        if not wait(lambda: os.path.exists(s.f) and os.path.getsize(s.f) > 200000, 30, 0.03):
            raise RuntimeError("nothing was rendered: " + str(s.r.windows()))
        time.sleep(0.05)
        return [float(x) for x in s.L(PIC + f'return pic("{s.f}")').split()]

    @staticmethod
    def diff(a, b):
        from math import log10

        top = 10 * log10(max(max(a), max(b))) - 60
        t = k = 0
        for x, y in zip(a, b):
            x = max(10 * log10(x), top)
            y = max(10 * log10(y), top)
            if x > top or y > top:
                t += abs(x - y)
                k += 1
        return t / k if k else 0.0


# prepared knobs that change nothing with the start sound and cannot know it, with the reason
SILENT = {
    "Vital": {
        "Macro 1": "a macro turns what the sound gives it, the start sound gives it nothing",
        "Macro 2": "as Macro 1",
        "Macro 3": "as Macro 1",
        "Macro 4": "as Macro 1",
        "Wave": "the start sound has a wavetable with one frame, which no parameter tells",
    },
    "Dexed": {
        "Feedback": "the start sound feeds back operator 6, which is far below the others in level",
        "OP 4": "far below the others in level",
        "OP 5": "as OP 4",
        "OP 6": "as OP 4",
    },
    "Six Sines": {
        "Saturation": "chooses what Drive does, and Drive starts at 0",
        "Low Pass": "the start sound is one sine, there is nothing above it to take away",
    },
    "TAL": {
        "Volume Env": "the switch that lets the four knobs below it shape the volume. They stand at the shape of a key: open while it is held"
    },
    "Hive": {
        "Osc 1": "the sub oscillator plays the same note 4 dB louder",
        "Detune": "the seven voices start at random places, so two renders differ as much as two settings",
        "Decay": "as Detune",
        "Sub 1": "as Detune",
        "Sustain": "as Detune",
        "Release": "as Detune",
        "Volume": "as Detune",
        "Glide": "as Detune",
        "Delay": "as Detune",
        "Reverb": "as Detune",
    },
}
# what the reason in the tooltip says is done here, and then the knob must be heard: plug-in -> (what is turned, knobs)
WAKE = {
    "ReaSynth": [({"Square": 1}, ["Pulse Width"]), ({"Sustain": 0.3}, ["Decay"])],
    "Surge XT": [
        ({"Voices": 0.3}, ["Unison Detune"]),
        ({"Type": 0.066, "Cutoff": 0.35}, ["Cutoff", "Resonance", "Env Amount"]),
        ({"Type": 0.066, "Cutoff": 0.35, "Env Amount": 0.8}, ["Attack", "Sustain"]),
        ({"Type": 0.066, "Cutoff": 0.35, "Env Amount": 0.8, "Sustain": 0.3}, ["Decay"]),
        ({"Sustain@2": 0.3}, ["Decay@2"]),
    ],
    "Diva": [({"#38": 0.5}, ["Release"])],
    "Dexed": [
        ({"Pitch": 0.5}, ["Rate", "Wave"]),
        ({"#1816443214": 1}, ["Volume"]),
        ({"Cutoff": 0.5}, ["Resonance"]),
    ],
    "Vital": [
        ({"Voices": 0.4}, ["Detune"]),
        ({"Filter 1": 1}, ["Cutoff", "Resonance", "Drive"]),
        ({"Sustain": 0.3}, ["Decay"]),
    ],
    "Odin2": [({"Cutoff": 0.4, "Env Amount": 0.8}, ["Attack", "Decay"])],
    "TAL": [
        ({"Volume Env": 1}, ["Attack", "Sustain", "Release"]),
        ({"Volume Env": 1, "Sustain": 0.3}, ["Decay"]),
        ({"Vibrato": 0.5}, ["Rate"]),
    ],
    "Six Sines": [({"Saturation": 0.5}, ["Drive"]), ({"#523": 0.5}, ["Portamento"])],
}


def test_heard(T, *only):
    """is every prepared knob heard with the start sound, at one end or the other? One that is not must be dim and say why, or stand in SILENT; doing what it says must wake it"""
    if not shutil.which("bwrap"):
        print("  bwrap is missing, real plug-ins are not started")
        return
    r = lab(ini={"undomaxmem": 0})
    walled(r)
    with r:
        r.close_about()
        e = Ear(r)
        L = e.L
        FIND = 'local C={} for _,g in ipairs(lay().blocks[1].groups) do for _,c in ipairs(g) do C[#C+1]=c end end local function by(n) local a,k=n:match("^(.-)@(%d+)$") n=a or n k=tonumber(k) or 1 for _,c in ipairs(C) do if c.label==n then k=k-1 if k==0 then return c end end end end '
        for n, plug in (
            ("ReaSynth", "ReaSynth"),
            ("Surge XT", "VST3i: Surge XT"),
            ("Diva", "VST3i: Diva"),
            ("Hive", "VST3i: Hive"),
            ("Dexed", "VST3i: Dexed"),
            ("Vital", "VST3i: Vital"),
            ("Odin2", "VST3i: Odin2"),
            ("TAL", "VST3i: TAL U-No-LX-V2"),
            ("Six Sines", "VST3i: Six Sines (BaconPaul)"),
        ):
            if only and not any(n.lower().startswith(o.lower()) for o in only):
                continue
            if not e.new(plug):
                print("  not installed, skipped:", n)
                continue
            # voices that start anywhere: the mean of three
            a = e.render()
            near = max(e.diff(a, e.render()) for _ in range(3))
            K = 1 if near < 1 else 3
            a = e.render(K)
            near = near if K == 1 else max(e.diff(a, e.render(K)) for _ in range(3))
            limit = max(1.6 * near, 0.4)

            # c: Lua for a control; the largest difference between its two ends and where it stands
            def ends(c):
                d = []
                at = []
                for x in (0, 1):
                    # TAL loses a note now and then: the lesser of two
                    L(
                        FIND
                        + f'local c={c} OLD=OLD or E.raw(T(1),c.main) if c.kind=="knob" then E.set(T(1),c,{x}) E.release(T(1),c) else E.pick(T(1),c,{x}) end'
                    )
                    time.sleep(0.2)
                    q = min(
                        (
                            (e.diff(base, z), z)
                            for z in (e.render(K) for _ in range(1 if K > 1 else 2))
                        ),
                        key=lambda z: z[0],
                    )
                    at.append(q[1])
                    d.append(q[0])
                L(
                    FIND
                    + f"local c={c} r.TrackFX_SetParamNormalized(T(1),0,c.main.p,OLD) r.TrackFX_EndParamEdit(T(1),0,c.main.p) OLD=nil"
                )
                time.sleep(0.1)
                return max(d + [e.diff(*at)])

            base = a
            dead = []
            dim = []
            late = []
            for i, line in enumerate(
                L(
                    FIND
                    + 'local o={} for i,c in ipairs(C) do o[i]=c.label.."\\t"..tostring(E.asleep(T(1),c)) end return table.concat(o,"\\n")'
                ).split("\n")
            ):
                label, why = line.split("\t")
                d = ends(f"C[{i + 1}]")
                if d > limit and why != "nil":
                    d = min(d, ends(f"C[{i + 1}]"))
                if d > limit:
                    if why != "nil":
                        late.append((label, why, round(d, 1)))
                elif why != "nil":
                    dim.append(label)
                elif label not in SILENT.get(n, {}):
                    dead.append((label, round(d, 2)))
            print(f"    {n}: two renders differ by {near:.2f} dB, dim: {', '.join(dim) or 'none'}")
            T.check(n + ": every bright knob is heard", not dead, dead)
            T.check(n + ": no dim knob is heard", not late, late)
            for do, knobs in WAKE.get(n, []):
                e.new(plug)
                for k, v in do.items():
                    L(
                        (
                            f'local f=lay().blocks[1].f local p for i=0,f.count-1 do local _,a=r.TrackFX_GetParamIdent(T(1),0,i) if a:match(":(.*)")=="{k[1:]}" then p=i end end r.TrackFX_SetParamNormalized(T(1),0,p,{v}) r.TrackFX_EndParamEdit(T(1),0,p)'
                            if k[0] == "#"
                            else FIND
                            + f'local c=by("{k}") if c.kind=="knob" then E.jump(T(1),c,{v}) else E.pick(T(1),c,{v}) end'
                        )
                    )
                    time.sleep(0.4)
                base = e.render(K)
                for k in knobs:
                    why = L(FIND + f'return tostring(E.asleep(T(1),by("{k}")))')
                    d = ends(f'by("{k}")')
                    T.check(
                        f"{n}: {k} after {', '.join(q + ' ' + str(v) for q, v in do.items())}",
                        why == "nil" and d > limit,
                        (why, round(d, 2), round(limit, 2)),
                    )


def test_late(T, *only):
    """plug-ins that tell REAPER an old value after Undo, Redo, opening and copying: the engine must know what plays. The judge is the rendered sound; Vital stands for those that answer right"""
    if not shutil.which("bwrap"):
        print("  bwrap is missing, real plug-ins are not started")
        return
    r = lab(ini={"undomaxmem": 100})
    walled(r)
    ck = T.check
    import random

    with r:
        r.close_about()
        e = Ear(r)
        L = e.L
        sl = time.sleep
        raw = lambda n: float(L(f'return ("%.6f"):format(E.raw(T(1),(ctl("{n}")).main))'))
        api = lambda n: float(
            L(
                f'local m=ctl("{n}").main return ("%.6f"):format(r.TrackFX_GetParamNormalized(T(1),m.f.fx,m.p))'
            )
        )
        for n, plug, knobs in (
            ("Surge XT", "VST3i: Surge XT", ("Volume", "Pan")),
            ("Six Sines", "VST3i: Six Sines (BaconPaul)", ("Volume", "Pan")),
            ("Vital", "VST3i: Vital", ("Volume",)),
        ):
            if only and not any(n.lower().startswith(o.lower()) for o in only):
                continue
            if not e.new(plug):
                print("  not installed, skipped:", n)
                continue
            # the table: what the state says against REAPER, right after both were set
            q = L(
                'math.randomseed(7) N=0 for _,g in ipairs(lay().blocks[1].groups) do for _,c in ipairs(g) do if c.kind=="knob" then N=N+1 E.set(T(1),c,.1+.8*math.random()) E.release(T(1),c) end end end return N'
            )
            sl(1.6)
            bad = L(
                'local o={} E.layout(T(1)) for _,g in ipairs(lay().blocks[1].groups) do for _,c in ipairs(g) do if c.kind=="knob" then local a,b=E.raw(T(1),c.main),r.TrackFX_GetParamNormalized(T(1),c.main.f.fx,c.main.p) if E.unknown(T(1),c) then o[#o+1]=c.label.." unknown" elseif math.abs(a-b)>.03 then o[#o+1]=("%s %.3f %.3f"):format(c.label,a,b) end end end end return table.concat(o,", ")'
            )
            ck(f"{n}: the state says what REAPER says, {q} knobs", bad == "", bad)
            if n != "Vital":  # and every seventh of all its parameters, for knobs of your own
                q = int(
                    L("PP={} for p=4,lay().blocks[1].f.count-1,7 do PP[#PP+1]=p end return #PP")
                )
                # Six Sines forgets what is more than 128 at once
                for i in range(1, q + 1, 50):
                    L(
                        f"local f=lay().blocks[1].f for i={i},math.min(#PP,{i + 49}) do r.TrackFX_SetParamNormalized(T(1),f.fx,PP[i],.1+.8*math.random()) r.TrackFX_EndParamEdit(T(1),f.fx,PP[i]) end"
                    )
                    sl(0.12)
                sl(1.5)
                bad = L(
                    'local f=lay().blocks[1].f local o,no={},0 for _,p in ipairs(PP) do local m={f=f,p=p} local a,b=E.raw(T(1),m),r.TrackFX_GetParamNormalized(T(1),f.fx,p) if E.unknown(T(1),{main=m}) then no=no+1 elseif math.abs(a-b)>.03 then o[#o+1]=("%s %.3f %.3f"):format(({r.TrackFX_GetParamName(T(1),f.fx,p)})[2],a,b) end end return table.concat(o,", ")..";"..no'
                )
                ck(f"{n}: ... also for {q} of all its parameters", bad.startswith(";"), bad)
                print(f"    {n}: {bad.split(';')[-1]} of {q} have a range nobody knows")
            e.new(plug)
            L('r.Undo_OnStateChangeEx2(0,"new",-1,-1)')
            sl(0.8)
            stale = 0
            for k in knobs:
                a = e.render()
                v0 = raw(k)
                L(f'G=E.begin(T(1),"x",{{(ctl("{k}"))}}) E.turn(G,1,.3)')
                sl(0.05)
                L("E.turn(G,1,.2) E.finish(G)")
                sl(0.9)
                b = e.render()
                v1 = raw(k)
                d = e.diff(a, b)
                ck(f"{n}, {k}: it is turned, and heard", abs(v1 - v0) > 0.1 and d > 1, (v0, v1, d))
                L("r.Undo_DoUndo2(0)")
                sl(0.7)
                stale += abs(api(k) - v0) > 0.01
                c = e.render()
                ck(
                    f"{n}, {k} after Undo: the knob stands where the sound is",
                    abs(raw(k) - v0) < 0.003 and e.diff(a, c) < d / 8,
                    (v0, raw(k), "REAPER", api(k), e.diff(a, c), d),
                )
                t = L(f'return E.shown(T(1),(ctl("{k}")))')
                L("r.Undo_DoRedo2(0)")
                sl(0.7)
                c = e.render()
                ck(
                    f"{n}, {k} after Redo",
                    abs(raw(k) - v1) < 0.003 and e.diff(b, c) < d / 8,
                    (v1, raw(k), "REAPER", api(k), e.diff(b, c)),
                )
                L("r.Undo_DoUndo2(0)")
                sl(0.7)
                L(
                    f'local c=ctl("{k}") G=E.begin(T(1),"x",{{c}}) E.turn(G,1,G.list[1].at-.02) E.finish(G)'
                )
                sl(0.7)
                c = e.render()
                ck(
                    f"{n}, {k}: the next turn starts there, without a jump",
                    abs(raw(k) - v0) < 0.05 and (k == "Pan" or e.diff(a, c) < d / 3),
                    (v0, raw(k), e.diff(a, c), d),
                )
                L("r.Undo_DoUndo2(0)")
                sl(0.7)
                x = L(f'local c=ctl("{k}") return tostring(E.jump(T(1),c,.2))')
                sl(0.7)
                c = e.render()
                ck(
                    f"{n}, {k}: a jump to the value that REAPER still names arrives",
                    x == "true" and e.diff(b, c) < d / 8,
                    (x, e.diff(b, c), d),
                )
                L("r.Undo_DoUndo2(0)")
                sl(0.6)
            print(f"    {n}: REAPER itself was wrong after {stale} of {len(knobs)} Undos")
            if n != "Vital":
                ck(f"{n}: still needs this", stale > 0)
            # the step holds the last value of the turn, not the one before it: Six Sines takes a moment
            k = knobs[0]
            q = []
            for _ in range(6 if n != "Vital" else 2):
                L(f'E.jump(T(1),ctl("{k}"),.8)')
                sl(0.4)
                L(f'G=E.begin(T(1),"x",{{(ctl("{k}"))}}) E.turn(G,1,.5)')
                sl(0.05)
                L("E.turn(G,1,.3) E.finish(G)")
                v1 = raw(k)
                sl(0.4)
                L("r.Undo_DoUndo2(0)")
                sl(0.4)
                L("r.Undo_DoRedo2(0)")
                sl(0.5)
                q.append(round(raw(k) - v1, 3))
            ck(f"{n}: Redo brings the last value of the turn", not any(q), q)
            # the start sound has its filter asleep: choosing a type wakes it, in one step
            if n == "Surge XT":
                a = e.render()
                x = L(
                    'E.jump(T(1),ctl("Pan"),.5) r.Undo_OnStateChangeEx2(0,"before",-1,-1) return tostring(E.asleep(T(1),ctl("Cutoff")))'
                )
                sl(0.7)
                q = L('return tostring(E.pick(T(1),ctl("Type"),.066))')
                sl(1)
                b = e.render()
                ck(
                    "Surge XT: a type wakes the filter, in one step",
                    x != "nil"
                    and q == "true"
                    and L('return tostring(E.asleep(T(1),ctl("Cutoff")))..r.Undo_CanUndo2(0)')
                    == "nilReaPertino: Type"
                    and e.diff(a, b) > 1,
                    (
                        x,
                        q,
                        L('return tostring(E.asleep(T(1),ctl("Cutoff")))..r.Undo_CanUndo2(0)'),
                        e.diff(a, b),
                    ),
                )
                L("r.Undo_DoUndo2(0)")
                sl(1)
                c = e.render()
                ck(
                    "... undone: the old sound, asleep again",
                    e.diff(a, c) < 0.6
                    and L('return tostring(E.asleep(T(1),ctl("Cutoff")))..r.Undo_CanUndo2(0)')
                    != "nilReaPertino: Type",
                    (
                        e.diff(a, c),
                        L('return tostring(E.asleep(T(1),ctl("Cutoff")))..r.Undo_CanUndo2(0)'),
                    ),
                )
            # a copy of the track, and the project opened again
            k = knobs[0]
            L(f'E.jump(T(1),ctl("{k}"),.35)')
            sl(0.9)
            v = raw(k)
            L("r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40062,0)")
            sl(1.5)
            q = float(L(f'return E.raw(T(2),(ctl("{k}",1,2)).main)'))
            ck(f"{n}: a copy of the track", abs(q - v) < 0.003, (v, q))
            n0 = L("return tostring(r.Undo_CanUndo2(0))")
            L(
                f'r.DeleteTrack(T(2)) r.Main_SaveProjectEx(0,"{r.dir}/late.rpp",0) r.Main_openProject("noprompt:{r.dir}/late.rpp")',
                90,
            )
            sl(2)
            n1 = L('return r.GetProjectStateChangeCount(0).." "..r.IsProjectDirty(0)')
            q = raw(k)
            [(raw(j), L(f'return E.shown(T(1),(ctl("{j}")))')) for j in knobs]
            sl(0.5)
            ck(f"{n}: the project opened again", abs(q - v) < 0.003, (v, q))
            ck(
                "... looking changes nothing",
                L('return r.GetProjectStateChangeCount(0).." "..r.IsProjectDirty(0)') == n1,
                n1,
            )
            cost = float(
                L(
                    'local c=ctl("%s") local a=r.time_precise() for i=1,20 do r.MarkTrackItemsDirty(T(1),r.GetTrackMediaItem(T(1),0)) r.Undo_OnStateChangeEx2(0,"c"..i,-1,-1) E.raw(T(1),c.main) end local b=r.time_precise() for i=1,20 do r.Undo_OnStateChangeEx2(0,"d"..i,-1,-1) end return ((b-a)-(r.time_precise()-b))/20*1000'
                    % k
                )
            )
            print(f"    {n}: {cost:.1f} ms for each change of the project")


def test_records(T, seeds=("1", "2", "3")):
    """which layout belongs to which plug-in: random orders, copies, moves, deletes, Undo and Redo, compared with a simple list in Python that knows nothing of GUIDs"""
    import random

    READ = """local out={} for i=1,r.CountTracks(0) do local t=T(i) local L=E.layout(t) local at={} for _,b in ipairs(L.blocks) do at[b.guid]=b.fx end local q={} for _,b in ipairs(L.blocks) do local s="-" if b.source=="own" then local c=b.groups[1][1] s=c.label local m=c.maps[2] if m then s=s..">"..(m.f and m.p and tostring(at[m.f.guid]) or "?") end end q[#q+1]=b.name..":"..s end out[#out+1]=table.concat(q," ") end return table.concat(out,"|")"""
    r = lab(ini={"undomaxmem": 100})
    ck = T.check
    with r:
        L = lambda c, t=60: r.lua(LUA + c, timeout=t)
        L(f'r.Main_SaveProjectEx(0,"{r.dir}/none.rpp",0)')

        def one(seed, panel, steps):
            R = random.Random(seed)
            L(f'r.Main_openProject("noprompt:{r.dir}/none.rpp")')
            r.lua(f'E=dofile("{ENGINE}") ' + ("E.watch()" if panel else ""))
            now = [[], []]
            L(
                'r.InsertTrackAtIndex(0,true) r.InsertTrackAtIndex(1,true) r.Undo_OnStateChangeEx2(0,"start",-1,-1)'
            )
            ahead = []
            uid = [0]
            n = [0]
            copy = lambda m: [[dict(f) for f in t] for t in m]

            def expect():
                o = []
                for t in now:
                    at = {f["id"]: i for i, f in enumerate(t)}
                    o.append(
                        " ".join(
                            f["kind"]
                            + ":"
                            + (f["label"] or "-")
                            + (
                                ""
                                if not f["label"] or f["to"] is None
                                else ">" + str(at.get(f["to"], "?"))
                            )
                            for f in t
                        )
                    )
                return "|".join(o)

            log = []
            past = [copy(now)]

            def did(what, code):  # one step of ours, with its Undo
                L("r.Undo_BeginBlock2(0) " + code + f' r.Undo_EndBlock2(0,"{what}",-1)')
                past.append(copy(now))
                ahead.clear()
                log.append(what)

            for step in range(steps):
                ti = R.randrange(len(now)) if now else None
                w = R.choice(
                    [
                        "add",
                        "add",
                        "edit",
                        "edit",
                        "edit",
                        "cross",
                        "reset",
                        "move",
                        "move",
                        "away",
                        "away",
                        "delete",
                        "twin",
                        "twin",
                        "undo",
                        "undo",
                        "redo",
                        "gone",
                        "open",
                    ]
                )
                # nobody looks until a track is duplicated at the end
                if not panel:
                    w = "twin" if step == steps - 1 else "edit" if w == "twin" else w
                t = now[ti] if now else None
                fi = R.randrange(len(t)) if t else None
                if w == "add" and t is not None and len(t) < 6:
                    k = R.choice(["ReaComp", "ReaGate", "ReaComp", "ReaDelay"])
                    uid[0] += 1
                    t.append(dict(id=uid[0], kind=k, label=None, to=None))
                    did(f"add {k} to {ti}", f'r.TrackFX_AddByName(T({ti + 1}),"{k}",false,-1)')
                elif w in ("edit", "cross") and fi is not None:
                    n[0] += 1
                    f = t[fi]
                    f["label"], f["to"] = f"N{n[0]}", None
                    o = R.randrange(len(t)) if w == "cross" and len(t) > 1 else fi
                    if o != fi:
                        f["to"] = t[o]["id"]
                    did(
                        f"{w} {ti}.{fi}",
                        f'local L=lay({ti + 1}) local a,z for _,b in ipairs(L.blocks) do if b.fx=={fi} then a=b end if b.fx=={o} then z=b end end E.edit(T({ti + 1}),a,function(gs) local c=gs[1][1] c.label="N{n[0]}" c.live=nil c.maps={{c.maps[1],{"(E.target(T(%d),a,z.f,1))" % (ti + 1) if o != fi else "nil"}}} end)',
                    )
                elif w == "reset" and fi is not None and t[fi]["label"]:
                    t[fi].update(label=None, to=None)
                    did(
                        f"reset {ti}.{fi}",
                        f"for _,b in ipairs(lay({ti + 1}).blocks) do if b.fx=={fi} then RESET=E.reset(T({ti + 1}),b) end end",
                    )
                elif w == "move" and t and len(t) > 1:
                    b = R.randrange(len(t))
                    if b == fi:
                        continue
                    t.insert(b, t.pop(fi))
                    did(
                        f"move {ti}.{fi} to {b}",
                        f"r.TrackFX_CopyToTrack(T({ti + 1}),{fi},T({ti + 1}),{b},true)",
                    )
                elif w == "away" and fi is not None and len(now) > 1:
                    u = R.choice([i for i in range(len(now)) if i != ti])
                    now[u].append(t.pop(fi))
                    did(
                        f"{ti}.{fi} to track {u}",
                        f"r.TrackFX_CopyToTrack(T({ti + 1}),{fi},T({u + 1}),r.TrackFX_GetCount(T({u + 1})),true)",
                    )
                elif w == "delete" and fi is not None:
                    t.pop(fi)
                    did(f"delete {ti}.{fi}", f"r.TrackFX_Delete(T({ti + 1}),{fi})")
                elif w == "twin" and t is not None and len(now) < 5 + (not panel):
                    ids = {f["id"]: uid[0] + 1 + i for i, f in enumerate(t)}
                    uid[0] += len(t)
                    now.insert(
                        ti + 1,
                        [
                            dict(
                                f,
                                id=ids[f["id"]],
                                to=None if f["to"] is None else ids.get(f["to"], -1),
                            )
                            for f in t
                        ],
                    )
                    did(
                        f"duplicate {ti}",
                        f"r.SetOnlyTrackSelected(T({ti + 1})) r.Main_OnCommand(40062,0)",
                    )
                elif w == "gone" and panel and len(now) > 1:
                    now.pop(ti)
                    did(f"delete track {ti}", f"r.DeleteTrack(T({ti + 1}))")
                elif w == "undo" and len(past) > 1:
                    ahead.append(past.pop())
                    now[:] = copy(past[-1])
                    L("r.Undo_DoUndo2(0)")
                    log.append("undo")
                elif w == "redo" and ahead:
                    past.append(ahead.pop())
                    now[:] = copy(past[-1])
                    L("r.Undo_DoRedo2(0)")
                    log.append("redo")
                elif w == "open" and panel and R.random() < 0.4:
                    L(
                        f'r.Main_SaveProjectEx(0,"{r.dir}/m.rpp",0) r.Main_openProject("noprompt:{r.dir}/m.rpp")'
                    )
                    r.lua(f'E=dofile("{ENGINE}") E.watch()')
                    past[:] = [copy(now)]
                    ahead.clear()
                    log.append("save and open")
                else:
                    continue
                if panel:
                    # a change of a track without a step would cost Redo at the next click
                    TEXTS = 'local o={tostring(r.Undo_CanUndo2(0))..tostring(r.Undo_CanRedo2(0))} for i=1,r.CountTracks(0) do o[#o+1]=select(2,r.GetSetMediaTrackInfo_String(T(i),"P_EXT:reapertino_smart","",false)) end return table.concat(o,"|")'
                    b = L(TEXTS)
                    L("E.watch()")
                    a = L(TEXTS)
                    if a != b:
                        return f"the watch made a step: {b} -> {a}", log
                if not panel and step < steps - 1:
                    continue
                q = L(READ)
                x = expect()
                if q != x:
                    return f"{len(log)} steps, then {q} instead of {x}", log[-12:]
            return None, len(log)

        for s in seeds:
            for panel, steps in ((True, 90), (False, 12), (False, 25)):
                bad, log = one(int(s), panel, steps)
                ck(
                    f"random work {s}, {steps} steps, the panel is "
                    + ("open" if panel else "closed until a track was duplicated"),
                    bad is None,
                    (bad, log),
                )


def main():
    part = sys.argv[1] if len(sys.argv) > 1 else "engine"
    T = Report("smart " + part)
    globals()["test_" + part](
        T,
        *(
            [sys.argv[2:]]
            if part == "plugins"
            else [sys.argv[2:]]
            if part == "records" and sys.argv[2:]
            else sys.argv[2:]
        ),
    )
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
