#!/usr/bin/env python3
"""Track icons by name: the table, then the behaviour in REAPER.  test_track_icons.py [names] [lab]"""

from common import *
import re

NAMES = """
kick: Kick|Kick In|01_Kick In|KICK OUT|Kik|BD|bd 2|Bassdrum|Bass Drum|BassDrum|Kick Drum|Sub Kick|Kickin|808 Kick|Kick 808|Große Trommel|KickIn|Kicks
snare: Snare|Snare Top|Snaretop|SD|SN bot|Snr 2|Snare Drum|Rimshot|03-Snare_Bottom|Snare (Top)|Kleine Trommel|snares|Side Stick
clap: Clap|Claps|Hand Clap|Snaps|Clap Layer 2
hihat: HH|Hi-Hat|HiHat|hihats|Hat|Hats closed|Open Hat|OHH|CHH 1|Hi Hat Loop
cymbal: OH|OH L|Overheads|Overhead R|Crash|Ride 2|Cymbals|Becken|Rev Cymbal|OHs
tom: Tom|Toms|Floor Tom|Tom 1|FloorTom|Rack Tom Hi
drums: Drums|Drum Bus|Drum Stack|DRUMS (all)|Drumkit|Drum Kit|Schlagzeug|Drum Mix|Drum Room|Drumbus|Drm Grp|909|War Drum (song kick)|Acoustic Drums
percussion: Perc|Percs|Percussion|Congas|Bongo 2|Cowbell|Cow Bell|Taiko Ensemble|Perkussion|Pauken|Drums Perc|Timpani|PERCUSSION + AIR
shaker: Shaker|Shakers L|Maracas
tambourine: Tambourine|Tamb|Tamburin
loop: Loop|Drum Loop|Drumloop|Beat|Breakbeat 90bpm|Beats
bass: Bass|Bass Guitar|BassGuitar|Massive 808 Bass|Synth Bass|Bass Synth|E-Bass|eBass|Subbass|Sub|808|Bass DI|Bass (Amp)|Bassline|Guitar Bass|Bässe
upright_bass: Upright Bass|Kontrabass|Double Bass|Acoustic Bass
guitar: Gtr|GTR-L|GTR_R_02|Guitar|Lead Guitar|E-Gitarre|Egtr|Gitarre|Gitarren|Rhythm Guitars|Gitarrensolo|Guitar Solo|Git 1|Leadgitarre
acoustic_guitar: Acoustic Guitar|Ac Gtr|AcGtr|Plucked Nylon Guitar|Akustikgitarre|Akustik-Gitarre|Westerngitarre|12 String Guitar|12-String|Banjo|Ukulele
piano: Piano|Grand Piano|Klavier|Flügel|Fluegel|Flugel|FLÜGEL|Upright Piano|Pno|Klavierspur
keys: Keys|Rhodes|Wurli|E-Piano|Electric Piano|Keyboard|Tasten|EPiano 2|Cembalo
organ: Organ|Orgel|Hammond|Kirchenorgel|Barockorgel|Org
bells: Bells|Glocken|Glocke|Glockenspiel|Vibraphone|Marimba|Mallets|Music Box|Bell Synth
synth: Synth|Syn|Syn Lead|Lead Synth|Synths|Square Blip Lead|Supersaw|Stabs|Pluck 1
pad: Pad|Warm Pad|Synth Pad|Fläche|Flaeche|Strings Pad|Pads
arp: Arp|Arpeggio|Synth Arp|ARP 2
midi: MIDI|midi 4
strings: Strings|Str|Strings Legato|Streicher|String Quartet|Streichquartett|Synth Strings|ORCHESTRA|Pizz|Low Strings
violin: Violin|Violins 1|Geige|Geigen|Vln I|Viola|Bratsche
cello: Cello|Celli|Vc|Cellos
harp: Harp|Harfe
brass: Brass|Trumpet|Trompeten|French Horn|Horns|Posaune|Hörner|Bläser|Synth Brass|Tuba
sax: Sax|Alto Sax|Tenor Saxophone|Saxophon|Saxes
flute: Flute|Flöte|Floete|Flote|FLÖTE|Querflöte|Klarinette|Oboe|Flute (Bovo, live, muted)|Woodwinds
vocal: Vox|Vocals|Lead Vox 2 (dbl)|Lead Vocal|LeadVox|leadvox|Voc|LEAD - words|Gesang|Stimme|Stimme 2|Backing Vocals|BGV|BGVs|Voice|Gesangsspur|Hintergrundgesang|Hauptstimme|Vocal Bus|Chill Vocal Sequences|Vocal Chops|Mic 1|Answers - words|Priestess (sung)
choir: Choir|Chor|VOICES (from lead)|VOICES (from Guitar take)|Stimmen|Choirs|Kinderchor|Chöre|Synth Choir|Oohs|Gang Vocals|Soprano|VOICES (from the song)|Elf Choir|Crowd (alle zusammen, ja)|High harmony b (last refrain)|Chant - hook
voice: Voice Over|VoiceOver|VO|Narrator|Sprecher|Erzähler|Speech|Podcast
fx: FX|SFX|FX Bus|Vocal FX|Effekte|Effects 2|Impact
noise: Noise|White Noise|Riser|Risers 2|Rauschen|Sweep|Whoosh|Forest Wind (song riser)
reverb: Reverb|Rev|Vocal Reverb|Vox Rev|Plate|Reverb Bus|Drum Verb|Snare Reverb|Moonwell Hall|Rvb|Drumreverb
delay: Delay|Dly|Vocal Delay|Gtr Dly|Moon Echo|Tape Echo|Slapback|Delay (Vocal)
bus: Bus|Bus 1|Mix Bus|Aux 3|Group|Gruppe
click: Click|Metronome|Klick|Click Track
reference: Reference|Ref|Ref Track|Referenz|Rough Mix|REFERENCE original (muted)
audio: Audio|Audio 1|Aufnahme 3|Sample
-: Priestess|SPACES|Lead double R|Heavenly Shimmer|Basstard|Bastard|Snareless|Choirless|Lead|LEAD|Lead 2|Doing Science|Track 5|12|01|-|...|Chorus|Verse 2|Strophe|Anchor|Monitor|Kickass|Kickstarter|Hatred|Chat|That|Tomorrow|Tomato|Automation|Harpoon|Harpune|Padre|Padlock|Organic|Organization|Strangers|Stringent|Buster|Business|Keystone|Claptrap|Pianist|Sinus|Percy|Bride|Pride|Crashed|Ridley|Violinist|Cellophane|Saxony|Saxon|Flutter|Saxophonist|Bellevue|Synthetic|Arpad|Noisy|Clickbait|Refund|Echoes of|Delayed|Reverberation|Trevor|Revolver|Prologue|Vocabulary|Voltage|Invoice|Submarine|Übung|Ångström|Ночь|Крик in|北京|Session|Overdub|Solo|Left|Intro|Out|Take 3|(dbl)|()|[|%s|%d|Compass|Embassy|Drumherum|Stimmung|Abstimmung|Glockenturm|Hornisse|Geigerzähler|Hiphop|Hip Hop
"""


def cases():
    o = []
    for l in NAMES.strip("\n").split("\n"):
        k, n = l.split(": ", 1)
        o += [(x, "" if k == "-" else k) for x in n.split("|")]
    return o


def quote(s):
    return '"' + "".join(f"\\{b:03d}" for b in s.encode()) + '"'


def test_names():
    rep = Report("track names")
    T = rep.check
    c = cases()
    T(
        "at least 150 names, a quarter of them without a symbol",
        len(c) >= 150 and sum(not k for _, k in c) >= 40,
        len(c),
    )
    src = open(ROOT + "/scripts/reapertino_track_names.lua", encoding="utf-8").read()
    syms = re.findall(
        r'\{\s*"(\w+)",\s*"[^"]+",?\s*\}', src[src.index("M.SYMBOLS") : src.index("M.GROUPS")]
    )
    with lab() as r:
        code = f"local ok,N=pcall(dofile,[[{ROOT}/scripts/reapertino_track_names.lua]]) if not ok then error(N) end "
        got = r.lua(
            code
            + "local o={} for _,n in ipairs{"
            + ",".join(quote(n) for n, _ in c)
            + '} do o[#o+1]=N.match(n) or "" end return table.concat(o,"\\n")'
        ).split("\n")
        for (n, k), g in zip(c, got):
            T(f'"{n}"', g == k, f"{g or 'nothing'} instead of {k or 'nothing'}")
        T("one answer per name", len(got) == len(c), len(got))
        T(
            "every symbol has names",
            {k for _, k in c if k} == set(syms),
            {k for _, k in c if k} ^ set(syms),
        )
        g = r.lua(
            code
            + 'local s={} for _,x in ipairs(N.GROUPS) do for k in x[2]:gmatch("%S+") do s[#s+1]=k end end return table.concat(s," ")'
        ).split()
        T("the menu has every symbol once", sorted(g) == sorted(syms), set(g) ^ set(syms))
        T(
            "every symbol has a picture",
            {f[:-4] for f in os.listdir(ROOT + "/dist/track_icons/ReaPertino")} == set(syms),
            syms,
        )
        T("the theme can count them", len(syms) < 64)
        # time limits: the best of seven runs, against a loop with texts that takes about 35 to 40
        # ms on an idle machine, so that a busy or slow machine moves both
        code += 'local function best(f) local b=1e9 for i=1,7 do local a=reaper.time_precise() f(i) b=math.min(b,(reaper.time_precise()-a)*1000) end return b end local limit=best(function() for i=1,20000 do local s=("Lead Vox "..i):lower():gsub("%d+","") end end) '
        v, m = [
            float(x)
            for x in r.lua(
                code
                + 'return best(function(k) for i=1,5000 do N.match("Lead Vox "..i.." (dbl)"..k) end end)/25 .." "..limit'
            ).split()
        ]
        T("200 new names take less than 40 ms, once", v < m, (v, m))
        # a whole text as a name: only its beginning is read
        for what, x, k in (
            ("one endless word", '("bassx"):rep(10000)', ""),
            ("only brackets", '("("):rep(50000)', ""),
            ("a long text", '"Kick "..("bla "):rep(12000)', "kick"),
            ("a known word after an endless one", '("x"):rep(300).." Kick"', ""),
            ("umlauts", '("ö"):rep(25000)', ""),
        ):
            v = r.lua(
                code
                + f'local n,k={x} local v=best(function() k=N.match(n) end) return (k or "").."|"..v.."|"..limit'
            ).split("|")
            T(
                f"50,000 characters, {what}: {k or 'nothing'}, at once",
                v[0] == k and float(v[1]) < float(v[2]),
                v,
            )
        t = open(ROOT + "/KEYS.md", encoding="utf-8").read()
        m = open(ROOT + "/dist/reaper-menu-nokeys.ini", encoding="utf-8").read()
        T(
            "KEYS.md names the limit of 264 tracks; the icon entries are in the menus of --no-keys too",
            "track 264" in t and "do not exist" not in t and m.count("_RSREAPERTINO_ICONS") >= 3,
            m.count("_RSREAPERTINO_ICONS"),
        )
    return rep.end()


LUA = r"""
local r=reaper
function T(i) return r.GetTrack(0,i-1) end
function name(i,n,step) if step then r.Undo_BeginBlock2(0) end r.GetSetMediaTrackInfo_String(T(i),"P_NAME",n,true) if step then r.Undo_EndBlock2(0,"rename",-1) end end
function get(i,k) local _,v=r.GetSetMediaTrackInfo_String(T(i),k,"",false) return v end
function state() return r.IsProjectDirty(0).." "..tostring(r.Undo_CanUndo2(0)).." "..r.GetProjectStateChangeCount(0) end
N=N or dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_track_names.lua")
function shown()               -- the symbols that the theme shows now
  local p,o={},{}
  for i=0,499 do local n,_,v=r.ThemeLayout_GetParameter(i) if not n then break end local k=n:match("^lgIcon(%d+)$") if k then p[tonumber(k)]=v end end
  for i=0,r.CountTracks(0)-1 do local n=p[i//3] and p[i//3]>>i%3*8&63 or -1 o[#o+1]=n>0 and N.SYMBOLS[n][1] or n==0 and "-" or "?" end
  return table.concat(o," ")
end
"""
HELP = '\npcall(function() dofile(reaper.GetResourcePath() .. "/Scripts/ReaPertino/reapertino_control_bar_state.lua") end)\nreaper.SetExtState("test","user","runs",false)\n'
FIRST = "- bass vocal drums kick snare cymbal acoustic_guitar synth strings choir vocal"


def start(offset=0, helper=True, **extra):
    r = lab(
        offset,
        files={
            **files("dark13"),
            SCR_DIR + "/reapertino_control_bar_state.lua": ROOT
            + "/menus/reapertino_control_bar_state.lua",
            "Data/track_icons/ReaPertino": ROOT + "/dist/track_icons/ReaPertino",
            "reaper-extstate.ini": b"[ReaPertino]\npanel_inspector=0\n",
            **extra,
        },
        sws=True,
        ini={"undomaxmem": 256, "leftpanewid": 408, "help": 0},
    )
    open(r.dir + "/Scripts/__startup.lua", "a").write(HELP if helper else "")
    return r


def bright(col):
    """the colour of the icon, as symbols.tile_color computes it"""
    from parts import symbols

    l = 0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2] + 0.01
    g = max(1, min(4, 255 / (max(col) + 0.01), symbols.MIN / l))
    l *= g
    m = (symbols.MIN - l) / (255 - l) if l < symbols.MIN else 0
    return tuple(round((1 - m) * g * x + m * 255) for x in col)


def tiles(rep, r, L, what):
    """the track headers show the drawings of these symbols in the bright colour of their tracks"""
    from PIL import Image, ImageChops, ImageStat
    from parts import symbols, tcp
    from kit import Ctx

    c = Ctx("dark13")
    time.sleep(0.3)
    f = r.dir + "/s.png"
    r.shot(f)
    im = Image.open(f).convert("RGB")
    for i, k in what:
        y = int(L(f'return math.floor(r.GetMediaTrackInfo_Value(T({i}),"I_TCPY"))'))
        col = bright(
            [
                int(x)
                for x in L(
                    f'local a,b,c=r.ColorFromNative(r.GetTrackColor(T({i}))&0xFFFFFF) return a.." "..b.." "..c'
                ).split()
            ]
        )
        best = (999,)
        for suf, bg in tcp.grounds(c):
            e = Image.new("RGBA", (symbols.W, symbols.H), col + (255,))
            e.alpha_composite(symbols.picture(k, bg, 1))
            e = e.convert("RGB")
            best = min(
                [best]
                + [
                    (
                        sum(
                            ImageStat.Stat(
                                ImageChops.difference(
                                    im.crop((x, y + top, x + symbols.W, y + top + symbols.H)), e
                                )
                            ).mean
                        )
                        / 3,
                        x,
                        top,
                        suf,
                    )
                    for x in range(28, 110)
                    for top in range(80, 130)
                ]
            )
        rep.check(f"the header of track {i} shows the drawing of {k}", best[0] < 1.5, best)


OPEN = 'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/%s.rpp") '
SAVE = 'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/%s.rpp",8) '
STEP = lambda what, name: f'r.Undo_BeginBlock2(0) {what} r.Undo_EndBlock2(0,"{name}",-1) '


def build(tracks):
    """a new project with these tracks: (name, folder depth)"""
    return (
        'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/empty.rpp") for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end for i,x in ipairs{'
        + ",".join(f"{{{quote(n)},{d}}}" for n, d in tracks)
        + '} do r.InsertTrackAtIndex(i-1,false) r.GetSetMediaTrackInfo_String(T(i),"P_NAME",x[1],true) r.SetMediaTrackInfo_Value(T(i),"I_FOLDERDEPTH",x[2]) end '
    )


TREE = [
    ("Vocals", 1),
    ("Lead double", 0),
    ("Layer", 1),
    ("one", 0),
    ("Bass", -1),
    ("Reverb", 1),
    ("short", -1),
    ("Bus", 1),
    ("two", -1),
    ("Loops", 1),
    ("three", -2),
    ("DRUMS", 1),
    ("Room L", 0),
    ("Parallel", -1),
    ("Solo", 0),
]
KIDS = "vocal vocal - vocal bass reverb - - vocal loop vocal drums drums drums -"


def stacks(rep, r, L, shows, cmd):
    """a track whose name says nothing takes the symbol of the stack around it"""
    T = rep.check
    ext = lambda i, v: f'r.GetSetMediaTrackInfo_String(T({i}),"P_EXT:reapertino_icon","{v}",true) '
    undo = lambda: L("r.Undo_DoUndo2(0)")
    sym = lambda **k: " ".join(k.get("t" + str(i + 1), x) for i, x in enumerate(KIDS.split()))
    vocal = lambda x: KIDS.replace("vocal", x)
    L(SAVE % "empty")
    L(build(TREE))
    shows(
        'stacks: names, instruments through "Layer", "Bus" and "Loops", nothing from "Reverb"',
        KIDS,
        4,
    )
    L(SAVE % "tree")
    t = open(r.dir + "/tree.rpp").read()
    T("... nothing about it is saved", "reapertino_icon" not in t and "TRACKIMGFN" not in t)
    L(OPEN % "tree" + "S0=state()")
    time.sleep(2.5)
    shows("... the same in the opened project", KIDS)
    v = L('return tostring(state()==S0).." "..state()')
    T("... which is not changed", v.startswith("true 0 nil"), v)
    L(STEP('name(1,"Gitarren")', "x"))
    shows("... the stack gets a new name", vocal("guitar"))
    undo()
    shows("... undo", KIDS)
    L(STEP(ext(1, "piano"), "x"))
    shows("... a symbol by hand on the stack", vocal("piano"))
    undo()
    shows("... undo", KIDS)
    L(STEP(ext(1, "none"), "x"))
    shows('... "none" on the stack: nothing for its tracks', vocal("-"))
    undo()
    L(STEP(ext(3, "none"), "x"))
    shows('... "none" on the inner stack: nothing through it', sym(t4="-"))
    undo()
    L(STEP(ext(3, "cello"), "x"))
    shows("... the nearest stack counts", sym(t3="cello", t4="cello"))
    undo()
    for k in ("fx", "reverb", "delay", "click", "reference"):
        L(ext(3, k) + STEP('name(15,"Solo")', "x"))
        shows(f"... nothing from {k}", sym(t3=k, t4="-"))
        undo()
    for k in ("bus", "audio", "midi", "loop"):
        L(ext(3, k) + STEP('name(15,"Solo")', "x"))
        shows(f"... through {k}", sym(t3=k, t4="vocal"))
        undo()
    L(ext(3, "") + STEP(ext(2, "none") + ext(4, "kick"), "x"))
    shows("... a choice by hand on the track itself comes first", sym(t2="-", t4="kick"))
    L("r.SetOnlyTrackSelected(T(2)) r.SetTrackSelected(T(4),true) " + cmd("ICONS_SELECTED"))
    shows('... "by name" gives the symbol of the stack back', KIDS)
    L(STEP('name(2,"Geige")', "x"))
    shows("... so does its own name", sym(t2="violin"))
    undo()
    L('for _,i in ipairs{2,7,15} do r.TrackFX_AddByName(T(i),"ReaSynth",false,-1) end')
    shows("... an instrument only counts without a stack", sym(t7="midi", t15="midi"), 4)
    L("for _,i in ipairs{2,7,15} do r.TrackFX_Delete(T(i),0) end")
    shows("... and back", KIDS, 4)
    L(STEP("r.SetOnlyTrackSelected(T(2)) r.ReorderSelectedTracks(15,0)", "x"))
    v = KIDS.split()
    shows("... moved out of the stack", " ".join(v[:1] + v[2:] + ["-"]))
    undo()
    shows("... undo", KIDS)
    L(STEP("r.SetOnlyTrackSelected(T(15)) r.ReorderSelectedTracks(12,0)", "x"))
    shows("... moved into the drums", " ".join(v[:12] + ["drums"] + v[12:14]))
    undo()
    shows("... undo", KIDS)
    L("for i=1,15 do r.SetTrackColor(T(i),r.ColorToNative(90,190,120)) end")
    L(STEP("r.SetTrackColor(T(1),r.ColorToNative(230,170,60))", "x"))
    time.sleep(0.5)
    shows("... the stack gets another colour", KIDS)
    tiles(rep, r, L, [(1, "vocal"), (2, "vocal")])
    L(cmd("ICONS_BY_NAME"))
    shows("... switched off: nothing", " ".join("-" * 15))
    L(cmd("ICONS_BY_NAME"))
    shows("... switched on", KIDS)
    # 300 tracks, a hundred levels deep, no name says anything except the first
    L(build([("Vocals", 1)] + [("x", 1)] * 99 + [("y", 0)] * 199 + [("y", -100)]))
    v = L("return shown()").split()
    T(
        "300 tracks, 100 levels",
        wait(lambda: L("return shown()").split()[100:264] == ["vocal"] * 164, 6),
        L("return shown()")[-60:],
    )
    v = float(
        L(
            'local I=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_track_icons.lua") I.update() local best=99 for i=1,80 do local a=r.time_precise() I.update() best=math.min(best,(r.time_precise()-a)*1000) end return best'
        )
    )
    print(f"  one look at 300 tracks, 100 levels deep: {v:.2f} ms")
    T("one look takes less than 5 ms", v < 5, v)


def pictures(rep, r, L, shows, other, cmd):
    """pictures of ours as REAPER's own track icon: read, and only turned into our choice right after the user picked them in our theme"""
    T = rep.check
    pick = lambda i, k: STEP(
        f'r.GetSetMediaTrackInfo_String(T({i}),"P_ICON","ReaPertino/{k}.png",true)',
        "Set track icon",
    )
    both = lambda i=2: L(
        f'return get({i},"P_ICON"):match("[^/]*$").."|"..get({i},"P_EXT:reapertino_icon")'
    )
    can = lambda: L('return tostring(r.Undo_CanUndo2(0)).."|"..tostring(r.Undo_CanRedo2(0))')
    L(build([("one", 0), ("two", 0), ("Bass", 0)]) + SAVE % "plain")
    t = open(r.dir + "/plain.rpp").read()
    assert "NAME two" in t
    open(r.dir + "/withpic.rpp", "w").write(
        t.replace("NAME two", 'NAME two\n    TRACKIMGFN "ReaPertino/snare.png"', 1)
    )
    L(OPEN % "plain")
    time.sleep(0.5)
    L(OPEN % "withpic" + "S0=state()")
    shows("a project that comes with a picture of ours shows its symbol", "- snare bass")
    time.sleep(2.5)
    v = L('return tostring(state()==S0).." "..state()')
    T("... and is not changed", v.startswith("true 0 nil") and both() == "snare.png|", (v, both()))
    L(STEP('name(1,"Geige")', "x"))
    shows("... nor by the next step of the user", "violin snare bass")
    time.sleep(0.3)
    L(SAVE % "c")
    t = open(r.dir + "/c.rpp").read()
    T(
        "... the saved file has the picture as before",
        both() == "snare.png|" and "ReaPertino/snare.png" in t and "reapertino_icon" not in t,
        both(),
    )
    L(STEP('name(3,"Kick")', "x"))
    L("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0)")
    time.sleep(0.5)
    T("... nor by undo", both() == "snare.png|", both())
    L(OPEN % "plain")
    shows("picked by the user", "- - bass")
    time.sleep(0.3)
    L(pick(2, "harp"))
    shows("... the symbol comes", "- harp bass")
    T(
        "... as our choice, an undo step of its own",
        wait(lambda: both() == "|harp", 2) and can().startswith("ReaPertino: Choose track icon|"),
        (both(), can()),
    )
    L("r.Undo_DoUndo2(0)")
    time.sleep(2.5)
    T(
        "... undo: the picture is back and stays",
        both() == "harp.png|" and can() == "Set track icon|ReaPertino: Choose track icon",
        (both(), can()),
    )
    L("r.Undo_DoUndo2(0)")
    shows("... undo again: nothing", "- - bass")
    T("... no picture", both() == "|", both())
    L("r.Undo_DoRedo2(0)")
    time.sleep(0.4)
    L("r.Undo_DoRedo2(0)")
    time.sleep(0.4)
    T("... redo, redo", both() == "|harp", both())
    shows("... the symbol again", "- harp bass")
    L(
        OPEN % "withpic"
        + "r.SetOnlyTrackSelected(T(2)) "
        + cmd("ICONS_BY_NAME")
        + cmd("ICONS_SELECTED")
    )
    shows(
        '"by name" while the switch is off: a name that says nothing keeps the picture', "- snare -"
    )
    L(STEP('name(2,"Snare")', "x") + cmd("ICONS_SELECTED"))
    shows("... a known name takes its place", "- snare -")
    T("... as a choice by hand", both() == "|snare", both())
    L(cmd("ICONS_BY_NAME"))
    r.install_theme(other)
    L(OPEN % "plain")
    time.sleep(2.5)
    L(pick(2, "harp"))
    time.sleep(2.5)
    T(
        "with another theme a picked picture stays with REAPER",
        both() == "harp.png|" and can().startswith("Set track icon|"),
        (both(), can()),
    )
    r.install_theme(ROOT + "/dist/ColorThemes/ReaPertinoDark13.ReaperThemeZip")
    shows("... back in our theme its symbol shows", "- harp bass", 5)
    L(STEP('name(1,"Kick")', "x"))
    shows("... and after the next step", "kick harp bass")
    T("... the picture is still there", both() == "harp.png|", both())


def test_lab():
    rep = Report("track icons")
    T = rep.check
    sys.path.insert(0, ROOT + "/theme")
    with start() as r:
        r.install_theme(ROOT + "/dist/ColorThemes/ReaPertinoDark13.ReaperThemeZip")
        r.scene(mixer=False)
        L = lambda c: r.lua(LUA + c)
        shown = lambda: L("return shown()")

        def shows(what, want, time=1.5):
            v = [""]
            ok = wait(lambda: v.__setitem__(0, shown()) or v[0] == want, time)
            return T(what, ok, v[0])

        P = FIRST.split()
        if not shows("the names of the demo project", FIRST):
            return rep.end()
        # opening a project: nothing in it changes
        L('r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/a.rpp",8)')
        t = open(r.dir + "/a.rpp").read()
        T("nothing about symbols is saved", "reapertino_icon" not in t and "TRACKIMGFN" not in t)
        op = 'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp") '
        L('r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/a.rpp") name(1,"x")')
        L(op + "S0=state()")
        shows("an opened project gets its symbols", FIRST)
        time.sleep(2.5)
        v = L('return tostring(state()==S0).." "..state()')
        T("and is not changed, without an undo step", v.startswith("true 0 nil"), v)
        # the picture on the screen is the drawing
        tiles(rep, r, L, [(i, P[i - 1]) for i in (2, 3, 5, 8)])
        # changes
        L('name(1,"Klavier",true)')
        P[0] = "piano"
        shows("a new name", " ".join(P))
        L('name(1,"Doing Science",true)')
        P[0] = "-"
        shows("a name that says nothing", " ".join(P))
        L('name(1,"Geige")')
        P[0] = "violin"
        shows("a new name by another script, without an undo step", " ".join(P), 4)
        L('r.InsertTrackAtIndex(0,true) name(1,"Bassdrum")')
        shows("a new track moves the others", " ".join(["kick"] + P), 4)
        L("r.DeleteTrack(T(1))")
        shows("and back", " ".join(P), 4)
        L("r.SetOnlyTrackSelected(T(1)) r.ReorderSelectedTracks(3,0)")
        shows("a moved track", " ".join(P[1:3] + P[:1] + P[3:]), 4)
        L("r.SetOnlyTrackSelected(T(3)) r.ReorderSelectedTracks(0,0)")
        shows("and back", " ".join(P), 4)
        L('name(1,"Lead",true) r.TrackFX_AddByName(T(1),"ReaSynth",false,-1)')
        P[0] = "midi"
        shows("an instrument without a clear name", " ".join(P), 4)
        L('name(4,"Bus",true)')
        P[3] = "-"
        shows("a stack keeps its own symbol when the name does not say more", " ".join(P))
        L('name(4,"Drum Bus",true)')
        P[3] = "drums"
        shows("a stack with a clear name", " ".join(P))
        # REAPER's own window: a picture of ours becomes a choice by hand, other pictures stay as they are
        L(op)
        P = FIRST.split()
        shows("opened again", FIRST)
        L("r.SetOnlyTrackSelected(T(2)) r.defer(function() r.Main_OnCommand(40899,0) end)")
        T("REAPER's window opens", wait(lambda: "Load image resource" in r.windows()))
        k = Keys(r.d)
        r.xkey("focus:Load image resource")
        [
            k.press(x)
            for x in (
                "shift+r",
                "e",
                "a",
                "shift+p",
                *"ertino",
                "slash",
                *"harp",
                "period",
                *"png",
                "enter",
            )
        ]
        P[1] = "harp"
        shows("a picture chosen in REAPER's window", " ".join(P), 4)
        v = L(
            'return get(2,"P_ICON").."|"..get(2,"P_EXT:reapertino_icon").."|"..tostring(r.Undo_CanUndo2(0))'
        )
        T(
            "it is a choice by hand now, REAPER shows no column for it",
            v.startswith("|harp|") and "icon" in v.lower(),
            v,
        )
        L('name(2,"Snare",true)')
        time.sleep(0.5)
        shows("a choice by hand stays when the name changes", " ".join(P))
        v = L('r.GetSetMediaTrackInfo_String(T(9),"P_ICON","amp.png",true) return get(9,"P_ICON")')
        time.sleep(2.5)
        T("a picture of the user stays", L('return get(9,"P_ICON")') == v and "amp.png" in v, v)
        L('r.GetSetMediaTrackInfo_String(T(9),"P_ICON","",true)')
        # commands
        cmd = lambda n: f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{n}"),0) '
        mark = lambda: L(
            'return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_ICONS_BY_NAME"))'
        )
        T("the switch is on at the start", mark() == "1", mark())
        T(
            '"by name" for the selected track',
            L(
                "r.SetOnlyTrackSelected(T(2)) "
                + cmd("ICONS_SELECTED")
                + 'return get(2,"P_EXT:reapertino_icon").."|"..r.Undo_CanUndo2(0)'
            )
            == "|ReaPertino: Track icons by name",
        )
        P[1] = "snare"
        shows("... follows the name again", " ".join(P))
        v = L("local a=state() " + cmd("ICONS_SELECTED") + 'return a.." -> "..state()')
        T(
            "... again: no undo step",
            v.split(" -> ")[0].rsplit(" ", 1)[0] == v.split(" -> ")[1].rsplit(" ", 1)[0],
            v,
        )
        L("r.Undo_DoUndo2(0)")
        P[1] = "harp"
        shows("... undo", " ".join(P))
        L("r.Undo_DoRedo2(0)")
        P[1] = "snare"
        shows("... redo", " ".join(P))

        def choose(tr, *press):
            L(f"r.SetOnlyTrackSelected(T({tr})) r.defer(function() {cmd('ICONS_CHOOSE')} end)")
            T("the menu opens", wait(lambda: "'menu'" in r.windows()), r.windows())
            time.sleep(0.2)
            [k.press(x) for x in press]
            T("the menu closes", wait(lambda: "'menu'" not in r.windows()))

        choose(3, "down", "down", "enter")
        P[2] = "-"
        shows("menu: none", " ".join(P))
        L('name(3,"Flöte",true)')
        time.sleep(0.5)
        shows("none stays when the name changes", " ".join(P))
        T(
            "and is saved",
            L(
                'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/b.rpp",0) return get(3,"P_EXT:reapertino_icon")'
            )
            == "none"
            and "reapertino_icon none" in open(r.dir + "/b.rpp").read(),
        )
        choose(3, "down", "down", "down", "right", "down", "enter")
        P[2] = "kick"
        shows("menu: first symbol of the first group", " ".join(P))
        T("one undo step", L("return r.Undo_CanUndo2(0)") == "ReaPertino: Choose track icon")
        choose(3, "down", "down", "down", "down", "right", "down", "enter")
        P[2] = "bass"
        shows("menu: first symbol of the second group", " ".join(P))
        choose(3, "up", "right", "up", "enter")
        P[2] = "audio"
        shows("menu: the very last symbol", " ".join(P))
        choose(3, "escape")
        shows("menu: nothing chosen", " ".join(P))
        choose(3, "down", "enter")
        P[2] = "flute"
        shows("menu: by name", " ".join(P))
        choose(3, "down", "down", "down", "right", "down", "enter")
        P[2] = "kick"
        shows("... kick again", " ".join(P))
        a = L("return state()")
        L(cmd("ICONS_BY_NAME"))
        shows(
            "switched off: only the choices by hand",
            " ".join("kick" if i == 2 else "-" for i in range(12)),
        )
        T("the check mark goes", mark() == "0")
        v = L("return state()")
        T(
            "the project does not change, no undo step",
            v.rsplit(" ", 1)[0] == a.rsplit(" ", 1)[0],
            (a, v),
        )
        L("r.SetOnlyTrackSelected(T(5)) " + cmd("ICONS_SELECTED"))
        shows(
            '"by name" while it is off stays',
            " ".join({2: "kick", 4: "kick"}.get(i, "-") for i in range(12)),
        )
        L(cmd("ICONS_BY_NAME"))
        shows("switched on", " ".join(P))
        T("the check mark comes", mark() == "1")
        L(
            "r.SetOnlyTrackSelected(T(1)) r.SetTrackSelected(T(1),false) "
            + cmd("ICONS_SELECTED")
            + cmd("ICONS_CHOOSE")
        )
        T("nothing selected: nothing happens", "'menu'" not in r.windows())
        # recording
        L('r.SetMediaTrackInfo_Value(T(12),"I_RECARM",1) r.Main_OnCommand(1013,0)')
        if T("REAPER records", wait(lambda: L("return r.GetPlayState()&4") == "4", 4)):
            D = lambda: L("return r.GetPlayState()&4") == "4"
            L('name(1,"Orgel",true)')
            P[0] = "organ"
            shows("while recording a new name counts", " ".join(P), 4)
            L('r.InsertTrackAtIndex(1,true) name(2,"Harfe")')
            shows("... a new track", " ".join(P[:1] + ["harp"] + P[1:]), 4)
            L("r.DeleteTrack(T(1))")
            shows("... a deleted one", " ".join(["harp"] + P[1:]), 4)
            L('r.InsertTrackAtIndex(0,true) name(1,"Orgel") r.DeleteTrack(T(2))')
            shows("... and back", " ".join(P), 4)
            L(
                "r.SetOnlyTrackSelected(T(2)) r.ReorderSelectedTracks(1,0) r.SetOnlyTrackSelected(T(1)) r.ReorderSelectedTracks(3,0)"
            )
            shows("... a moved one", " ".join(P[1:3] + P[:1] + P[3:]), 4)
            L("r.SetOnlyTrackSelected(T(3)) r.ReorderSelectedTracks(0,0)")
            shows("... and back", " ".join(P), 4)
            L(
                STEP(
                    'r.GetSetMediaTrackInfo_String(T(9),"P_ICON","ReaPertino/gong.png",true) r.GetSetMediaTrackInfo_String(T(9),"P_ICON","ReaPertino/bells.png",true)',
                    "Set track icon",
                )
            )
            P[8] = "bells"
            shows("... a picture picked in REAPER", " ".join(P), 4)
            time.sleep(2.3)
            T(
                "... but nothing is written into the project",
                L('return get(9,"P_ICON"):match("[^/]*$").."|"..get(9,"P_EXT:reapertino_icon")')
                == "bells.png|",
            )
            T("REAPER still records", D())
            L("r.defer(function() r.Main_OnCommand(40668,0) end)")
            wait(lambda: L("return r.GetPlayState()") == "0")
            L(
                'r.GetSetMediaTrackInfo_String(T(9),"P_ICON","",true) r.GetSetMediaTrackInfo_String(T(9),"P_EXT:reapertino_icon","",true)'
            )
            P[8] = "synth"
            shows("after it", " ".join(P), 4)
        # many tracks
        L(
            'r.PreventUIRefresh(1) for i=1,190 do r.InsertTrackAtIndex(12,true) name(13,"Vox "..i) end r.PreventUIRefresh(-1)'
        )
        T("200 tracks", wait(lambda: shown().split().count("vocal") >= 190, 6), shown()[-80:])
        L('for i=1,80 do r.InsertTrackAtIndex(202,true) name(203,"Bass") end')
        T(
            "after the 264th track the sound wave, and no error",
            wait(lambda: shown().split()[258:264] == ["bass"] * 6, 6),
            shown()[-90:],
        )
        L("for i=1,80 do r.DeleteTrack(T(203)) end")
        time.sleep(1)
        v = float(
            L(
                'local I=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_track_icons.lua") I.update() local best=99 for i=1,80 do local a=r.time_precise() I.update() best=math.min(best,(r.time_precise()-a)*1000) end return best'
            )
        )
        print(f"  one look at 202 tracks: {v:.2f} ms")
        T("a look at 202 tracks takes less than 5 ms", v < 5, v)
        # another theme, and back
        other = (
            os.path.expanduser(os.environ.get("REAPER_DIR") or "~/.local/opt/REAPER")
            + "/InstallData/ColorThemes/Default_7.0.ReaperThemeZip"
        )
        r.install_theme(other)
        time.sleep(2.5)
        T(
            "without our theme the scripts go on",
            shown().startswith("?") and L('return r.GetExtState("test","user")') == "runs",
            shown()[:40],
        )
        r.install_theme(ROOT + "/dist/ColorThemes/ReaPertinoDark13.ReaperThemeZip")
        T("back in our theme", wait(lambda: "vocal" in shown(), 4), shown()[:60])
        stacks(rep, r, L, shows, cmd)
        pictures(rep, r, L, shows, other, cmd)
        # errors: all start scripts share one table "reaper", so the test can break a function for the helper
        L(OPEN % "plain")
        shows("before the error", "- - bass")
        L(
            'G=r.GetTrackGUID ERRORS=0 r.GetTrackGUID=function() ERRORS=ERRORS+1 error("broken by the test") end'
        )
        L(STEP('name(1,"Kick")', "x"))
        time.sleep(5)
        v = int(L("return ERRORS"))
        T("an error: a few tries with pauses, not a flood", 1 <= v <= 3, v)
        T("... no window", not any(x in r.windows() for x in ("rror", "onsole")), r.windows())
        L("r.GetTrackGUID=G")
        shows("... it goes on by itself when the error is gone", "kick - bass", 12)
        v = L(
            'local g=r.ThemeLayout_GetParameter r.ThemeLayout_GetParameter=function(i) local n,a,b=g(i) if n=="lgIcon5" then n="gone" end return n,a,b end local ok,e=pcall(function() dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_track_icons.lua").update() end) r.ThemeLayout_GetParameter=g return tostring(ok).." "..tostring(e)'
        )
        T("a theme without one of the parameters is no error", v == "true nil", v)
    # a damaged table: the start script of the user and the control bar go on
    with start(**{SCR_DIR + "/reapertino_track_names.lua": b"this is no lua"}) as r:
        T(
            "a damaged file does not stop the start script",
            r.lua(
                'return reaper.GetExtState("test","user")..reaper.GetExtState("ReaPertinoLive","ControlBarState")'
            ).startswith("runs")
            and len(r.lua('return reaper.GetExtState("ReaPertinoLive","ControlBarState")')) > 2,
        )
        T("no error window", "rror" not in r.windows(), r.windows())
    # installed with --no-startup: the first command becomes the helper
    with start(helper=False) as r:
        r.install_theme(ROOT + "/dist/ColorThemes/ReaPertinoDark13.ReaperThemeZip")
        r.scene(mixer=False)
        L = lambda c: r.lua(LUA + c)
        shown = lambda: L("return shown()")

        def shows(what, want, time=1.5):
            v = [""]
            ok = wait(lambda: v.__setitem__(0, shown()) or v[0] == want, time)
            return T(what, ok, v[0])

        time.sleep(2.5)
        shows("without the helper there are no symbols", " ".join("-" * 12))
        L(SAVE % "empty")
        L(build([("Kick", 0), ("Bass", 0)]) + SAVE % "two")
        L(OPEN % "two" + 'S0=r.IsProjectDirty(0).." "..tostring(r.Undo_CanUndo2(0))')
        run = lambda n: L(
            f'r.defer(function() r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{n}"),0) end)'
        )
        mark = lambda: L(
            'return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_ICONS_BY_NAME"))'
        )
        run("ICONS_BY_NAME")
        T("switched off", wait(lambda: mark() == "0", 3), mark())
        run("ICONS_BY_NAME")
        shows("switched on again: the symbols come", "kick bass", 4)
        T("... with the check mark", mark() == "1", mark())
        T(
            "... no question about a running script",
            r.windows().count("ReaScript") == 0,
            r.windows(),
        )
        L(build([("Geige", 0), ("Klavier", 0), ("Solo", 0)]))
        shows("... and follow in the next project", "violin piano -", 4)
        v = L(OPEN % "two" + "return 1")
        shows("... and the one after it", "kick bass", 4)
        time.sleep(2.3)
        v = L('return tostring(r.IsProjectDirty(0).." "..tostring(r.Undo_CanUndo2(0))==S0)')
        T("... no undo step by the command that keeps running", v == "true", L("return state()"))
        L("r.SetOnlyTrackSelected(T(1))")
        run("ICONS_SELECTED")
        time.sleep(0.5)
        run("ICONS_BY_NAME")
        T(
            "... the other commands work beside it",
            wait(lambda: mark() == "0", 3) and "ReaScript" not in r.windows(),
            (mark(), r.windows()),
        )
        run("ICONS_BY_NAME")
        wait(lambda: mark() == "1", 3)
        L('name(2,"Orgel")')
        shows("... still followed", "kick organ", 4)
    return rep.end()


if __name__ == "__main__":
    sys.exit(
        max({"names": test_names, "lab": test_lab}[x]() for x in (sys.argv[1:] or ["names", "lab"]))
    )
