#!/usr/bin/env python3
"""The files that the scripts write for the user (scripts/reapertino_files.lua): written, written again and removed, on Linux and as Windows does it, where os.rename refuses
when there is a file of that name already. test_files.py"""

from common import *
import wave

SCRIPTS = ROOT + "/scripts"
# os.rename and the name of the system as on Windows. BUSY: the files that another program has open there
WINDOWS = """local rename,getenv=os.rename,os.getenv BUSY={}
os.getenv=function(n) if n=="REAPERTINO_OS" then return "win" end return getenv(n) end
os.rename=function(a,b) if BUSY[a] or BUSY[b] then return nil,"Permission denied",13 end local f=io.open(b,"rb") if f then f:close() return nil,"File exists",17 end return rename(a,b) end """
# everything that is kept, each twice: what is wrong, one in a line. It leaves no other files behind. Runs in the real REAPER for Windows as well
PROBE = """local r=reaper local bad={} local function ck(n,ok,why) if not ok then bad[#bad+1]=n..": "..tostring(why) end end
local HERE,RES="%s/",r.GetResourcePath()
local function get(p) local f=io.open(RES.."/"..p,"rb") if not f then return nil end local s=f:read("a") f:close() return s end
r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) r.TrackFX_AddByName(t,"ReaComp",false,-1)
local S=dofile(HERE.."reapertino_sounds.lua")
for i,l in ipairs{{"/a"},{"/a","/b ü"},{"/b ü"},{}} do ck("folders "..i,S.set_folders(l),"not written") ck("folders read "..i,table.concat(S.folders(),"|")==table.concat(l,"|"),table.concat(S.folders(),"|")) end
for i,on in ipairs{true,false,true} do ck("favorite "..i,S.set_favorite("x|1",on),"not written") ck("favorite read "..i,(get("Data/ReaPertino/favorites.txt")=="x|1\\n")==on,get("Data/ReaPertino/favorites.txt")) end
local E=dofile(HERE.."reapertino_pattern.lua") local X=dofile(HERE.."reapertino_pattern_edit.lua")(E)
for i,name in ipairs{"one","two","one"} do local ok,why=X.save("pattern",name,E.decode([==[%s]==])) ck("pattern "..i,ok,why) end ck("patterns read",#X.load_all()==2,#X.load_all()) ck("pattern deleted",X.delete("pattern","one") and #X.load_all()==1,#X.load_all())
for i=1,2 do r.TrackFX_SetParam(t,0,0,.1*i) local ok,why=S.plugins.save(t,"My Setting") ck("setting "..i,ok,why) SET=SET or get("FXChains/My Setting.RfxChain") end ck("the second setting is there",get("FXChains/My Setting.RfxChain")~=SET,"the first one") SET=nil
local C=dofile(HERE.."reapertino_smart_engine.lua")
for i=1,2 do local b=C.layout(t).blocks[1] C.edit(t,b,function(gs) gs[1][1].label="Std "..i end) b=C.layout(t).blocks[1] local ok,why=C.save_standard(b) ck("standard "..i,ok,why) KEY=b.key ck("standard read "..i,C.standard(KEY) and C.standard(KEY)[1][1].label=="Std "..i,"another") end
ck("standard removed",C.remove_standard(KEY) and not C.standard(KEY),"still there") KEY=nil
local W=S.files local A=RES.."/Data/ReaPertino/a.txt" for i=1,3 do ck("a file "..i,W.write(A,"text "..i) and get("Data/ReaPertino/a.txt")=="text "..i,get("Data/ReaPertino/a.txt")) end ck("removed",W.remove(A) and not get("Data/ReaPertino/a.txt"),"still there")
for _,d in ipairs{"Data/ReaPertino","Data/ReaPertinoSmartControls","FXChains"} do local i=0 while true do local f=r.EnumerateFiles(RES.."/"..d,i) if not f then break end if f:find("%%.tmp") or f:find("%%.before") then ck("left behind",false,f) end i=i+1 end end
r.DeleteTrack(t) return #bad==0 and "ok" or table.concat(bad,"\\n")"""


def probe(scripts):
    from test_steps import pat, row

    return PROBE % (scripts, pat([row(1, 60, "1x")]))


def main():
    T = Report("files")
    C = T.check
    with lab(sws=True, ini={"undomaxmem": 100}) as r:
        r.close_about()
        L = lambda c: r.lua(c)
        D = r.dir + "/Data/ReaPertino/"
        rd = lambda n: open(D + n).read() if os.path.exists(D + n) else None
        q = L(probe(SCRIPTS))
        C("written, written again, removed", q == "ok", q)
        L(WINDOWS)
        q = L(
            'local a=os.getenv("RP_OUT").."/a" local function put(p) local f=io.open(p,"w") f:write("x") f:close() end put(a) put(a.."2") return tostring((os.rename(a.."2",a)))'
        )
        C("the test itself: a second file is refused", q == "nil", q)
        q = L(probe(SCRIPTS))
        C("the same on Windows", q == "ok", q)
        # loops.txt is written in pieces
        L(
            f'LB=dofile("{SCRIPTS}/reapertino_loop_browser.lua") LB.places=function() return {{os.getenv("RP_OUT").."/my loops"}} end'
        )
        for i in (1, 2):
            os.makedirs(r.dir + "/my loops", exist_ok=True)
            with wave.open(f"{r.dir}/my loops/Beat {i} 120bpm.wav", "wb") as w:
                w.setparams((1, 2, 44100, 0, "NONE", ""))
                w.writeframes(bytes(2 * 88200))
            q = L('LB.scan() while LB.step(.05) do end return tostring(LB.fault).." "..#LB.list')
            C(
                f"the list of the loops is written, search {i}",
                q == f"nil {i}" and (rd("loops.txt") or "").count("\tlas\t") == i,
                (q, rd("loops.txt")),
            )
        # another program has the file open: the old one stays as it is
        L(
            f'W=dofile("{SCRIPTS}/reapertino_files.lua") P=os.getenv("RP_OUT").."/Data/ReaPertino/b.txt" W.write(P,"old")'
        )
        for n, busy in (("the old file", "P"), ("the new file", 'P..".tmp"')):
            q = L(
                f'BUSY={{[{busy}]=true}} local ok,why=W.write(P,"new") BUSY={{}} return tostring(ok)..": "..tostring(why)'
            )
            C(
                f"{n} is busy: said so, the old text stays, nothing is left",
                q == "false: the old file cannot be replaced"
                and rd("b.txt") == "old"
                and sorted(f for f in os.listdir(D) if f.startswith("b.")) == ["b.txt"],
                (q, rd("b.txt"), os.listdir(D)),
            )
        # REAPER was ended between the two steps
        os.rename(D + "b.txt", D + "b.txt.before")
        q = L(f'W=dofile("{SCRIPTS}/reapertino_files.lua") W.mend(P) return 1')
        C(
            "a file that still lies aside comes back",
            rd("b.txt") == "old" and not rd("b.txt.before"),
            os.listdir(D),
        )
        open(D + "b.txt.before", "w").write("older")
        L(f'W=dofile("{SCRIPTS}/reapertino_files.lua") W.mend(P) return 1')
        C("... never over a newer one", rd("b.txt") == "old", rd("b.txt"))
        L('W.write(P,"new")')
        C(
            "... and goes with the next one",
            rd("b.txt") == "new" and not rd("b.txt.before"),
            os.listdir(D),
        )
        open(D + "folders.txt.before", "w").write("/kept\n")
        os.path.exists(D + "folders.txt") and os.remove(D + "folders.txt")
        q = L(
            f'local S=dofile("{SCRIPTS}/reapertino_sounds.lua") return table.concat(S.folders(),"|")'
        )
        C("so do the folders of the user", q == "/kept", q)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
