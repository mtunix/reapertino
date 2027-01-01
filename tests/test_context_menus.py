#!/usr/bin/env python3
"""The right-click menus: opens each with the mouse, clicks every entry once and looks at what it did.  test_context_menus.py [classic|dark13] [menus, e.g. "Media|Mixer"] [entry]
REAPERTINO_MENU_OUT: folder with reaper-menu.ini, if not dist/. REAPERTINO_MENU_PICTURES: folder for a picture of each open menu"""

from common import *
import re, subprocess

sys.path.insert(0, ROOT)
import install as I

OUT = os.environ.get("REAPERTINO_MENU_OUT", ROOT + "/dist")
PICS = os.environ.get("REAPERTINO_MENU_PICTURES")
ROW, LINE, EDGE = 19, 8, 4  # heights in a menu at 100 %
# of a flat line REAPER kept no point at all before 7.67
REAPER = reaper_version() or (99, 0)
REDUNDANT = -1 if REAPER >= (7, 67) else -2
STATE = r"""local r=reaper local o={} local function p(k,v) o[#o+1]=k.."="..tostring(v) end local floor=math.floor
local function I(it) local t=r.GetActiveTake(it) if not t then return "empty" end local n=t and r.TakeIsMIDI(t) and select(2,r.MIDI_CountEvts(t)) or 0 local v=function(k) return r.GetMediaItemInfo_Value(it,k) end
 return string.format("%s|%.3f|%.3f|%d|%d|%d|%d|%d|%.2f|%.2f|%s|%d",r.GetTakeName(t),v"D_POSITION",v"D_LENGTH",v"B_MUTE",v"B_LOOPSRC",v"I_CUSTOMCOLOR",r.CountTakes(it),n,r.GetMediaItemTakeInfo_Value(t,"D_PITCH"),r.GetMediaItemTakeInfo_Value(t,"D_PLAYRATE"),v"I_CURTAKE",v"C_LOCK") end
p("items",r.CountMediaItems(0)) p("sel",r.CountSelectedMediaItems(0)) p("tracks",r.CountTracks(0)) p("tsel",r.CountSelectedTracks(0))
local a=r.GetSelectedMediaItem(0,0) p("item",a and I(a) or "") local all={} for i=0,r.CountMediaItems(0)-1 do all[#all+1]=I(r.GetMediaItem(0,i)) end p("all",table.concat(all,";"))
if a then local n,no=0,{} local t=r.GetActiveTake(a) if t and r.TakeIsMIDI(t) then local _,c=r.MIDI_CountEvts(t) for i=0,c-1 do local _,s,m,x,y,_,q,vel=r.MIDI_GetNote(t,i) no[#no+1]=floor(x).."/"..floor(y).."/"..q.."/"..vel..(s and "s" or "")..(m and "m" or "") end p("notes",table.concat(no," ")) p("nn",#no) p("nsel",select(2,table.concat(no," "):gsub("s",""))) end end
local t=r.GetSelectedTrack(0,0) or r.GetTrack(0,0) local function T(k) return floor(r.GetMediaTrackInfo_Value(t,k)) end p("track",select(2,r.GetTrackName(t))) p("tcolor",T"I_CUSTOMCOLOR") p("auto",T"I_AUTOMODE") p("depth",T"I_FOLDERDEPTH") p("compact",T"I_FOLDERCOMPACT") p("muted",T"B_MUTE") p("titems",r.CountTrackMediaItems(t)) p("env",r.CountTrackEnvelopes(t)) local x={} for i=0,r.TrackFX_GetCount(t)-1 do x[#x+1]=select(2,r.TrackFX_GetFXName(t,i)) end p("fx",table.concat(x,";")) local x={} for i=0,r.CountTrackEnvelopes(t)-1 do x[#x+1]=select(2,r.GetEnvelopeStateChunk(r.GetTrackEnvelope(t,i),"",false)):gsub("%s+"," ") end p("envs",table.concat(x,";")) p("icon",select(2,r.GetSetMediaTrackInfo_String(t,"P_ICON","",false)))
-- track alternatives are fixed lanes: how many, their names, the regions of the one that is heard
local ln,nm,hd=T"I_NUMFIXEDLANES",{},0 for i=0,ln-1 do nm[#nm+1]=select(2,r.GetSetMediaTrackInfo_String(t,"P_LANENAME:"..i,"",false)) end for i=0,r.CountTrackMediaItems(t)-1 do if r.GetMediaTrackInfo_Value(t,"C_LANEPLAYS:"..floor(r.GetMediaItemInfo_Value(r.GetTrackMediaItem(t,i),"I_FIXEDLANE")))>0 then hd=hd+1 end end p("lanes",ln) p("lanenames",table.concat(nm,"/")) p("laneheard",hd) p("laneshown",T"C_LANESCOLLAPSED")
local v,n=0,{} for i=0,r.CountTracks(0)-1 do local q=r.GetTrack(0,i) if r.IsTrackVisible(q,false) then v=v+1 end n[#n+1]=select(2,r.GetTrackName(q))..":"..floor(r.GetMediaTrackInfo_Value(q,"I_CUSTOMCOLOR")) end p("visible",v) p("names",table.concat(n,";"))
local m={} for i=0,select(1,r.CountProjectMarkers(0))-1 do local _,rg,x,y,s=r.EnumProjectMarkers(i) m[#m+1]=(rg and "R" or "M")..string.format("%.2f-%.2f",x,y)..s end p("markers",table.concat(m,";"))
local x,y=r.GetSet_LoopTimeRange(false,true,0,0,false) p("loc",string.format("%.3f %.3f",x,y)) p("cycle",r.GetSetRepeat(-1)) p("skip",select(2,r.GetProjExtState(0,"ReaPertino","skip_cycle"))) x,y=r.GetSet_ArrangeView2(0,false,0,0) p("view",string.format("%.2f %.2f",x,y)) p("len",r.GetProjectLength(0))
local e=r.GetTrackEnvelopeByName(r.GetTrack(0,11) or r.GetTrack(0,r.CountTracks(0)-1),"Volume") if e then local c=r.CountEnvelopePoints(e) local q={} local s=0 for i=0,c-1 do local _,tm,vl,sh,_,se=r.GetEnvelopePoint(e,i) if se then s=s+1 end q[#q+1]=string.format("%.2f/%.2f/%d",tm,r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e),vl),sh) end p("points",c) p("psel",s) p("curve",table.concat(q," ")) local _,ch=r.GetEnvelopeStateChunk(e,"",false) p("vis",ch:match("\nVIS (%d %d)")) p("act",ch:match("\nACT (%d)")) else p("points",-1) end
for _,k in ipairs{41209,40389,40549,40557,40903,40078,40083,40075,42323,43485,43487,41046,41916,40367,43204,40365,40370,40369,42398} do p(k,r.GetToggleCommandState(k)) end
local ed=r.MIDIEditor_GetActive() for _,k in ipairs{40042,40954,40056} do p("ed"..k,ed and r.GetToggleCommandStateEx(32060,k)==1 or ed and r.GetToggleCommandStateEx(32061,k)==1 or false) end
-- our panels in a docker have no title of their own: is this one open, and with which list?
p("lists",r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LISTS")).." "..r.GetExtState("ReaPertino","lists_page")) p("follow",r.GetExtState("ReaPertino","follow_stacks"))
p("undo",r.Undo_CanUndo2(0) or "") return table.concat(o,"\n")"""


# what must be true afterwards. b, a: state before and after, w: titles of the windows that came
def ch(*k):
    return lambda b, a, w: all(b.get(x) != a.get(x) for x in k)


def win(t):
    return lambda b, a, w: any(t in x for x in w)


def field(k):
    return lambda b, a, w: b["item"].split("|")[k] != a["item"].split("|")[k]


def field_is(k, v):
    return lambda b, a, w: a["item"].split("|")[k] == v


def num(k, d):
    return lambda b, a, w: int(a[k]) - int(b[k]) == d


# before 7.62 these commands have no check mark
def shown(k):
    return (
        ch(k)
        if REAPER >= (7, 62)
        else lambda b, a, w: a["undo"] == "Show/hide project markers/regions" != b["undo"]
    )


def val(k, v):
    return lambda b, a, w: a[k] == str(v)


def more(k, n=0):
    return lambda b, a, w: float(a[k]) > float(b[k]) + n


def less(k):
    return lambda b, a, w: float(a[k]) < float(b[k])


def both(*q):
    return lambda b, a, w: all(x(b, a, w) for x in q)


def undo(t):
    return lambda b, a, w: t in a["undo"] and a["undo"] != b["undo"]


NAME, POS, LEN, MUTE, LOOP, COLOR, TAKES, NOTES, PITCH, RATE, CUR = range(11)
at = lambda t: f"r.SetEditCurPos({t},false,false) "
loc = lambda a, b: f"r.GetSet_LoopTimeRange2(0,true,true,{a},{b},false) "
do = lambda *n: "".join(f"r.Main_OnCommand({x},0) " for x in n)
tr = lambda i: f"r.SetOnlyTrackSelected(r.GetTrack(0,{i})) "
halves = (
    at(16)
    + do(40012)
    + "for i=1,2 do r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0,2),i),true) end "
)
two = do(40639, 40639)
other = 'local i=r.GetSelectedMediaItem(0,0) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(i),"P_NAME","Other",true) r.SetMediaItemInfo_Value(i,"I_CUSTOMCOLOR",0x1204080) '
# a second point: a line with only its first point counts as empty, there is nothing to delete
alternative = 'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_ALTERNATIVE_%s"),0) '
second = tr(2) + alternative % "NEW"  # an empty one, after that of the three regions
third = second + alternative % "NEW"
line = (
    tr(2)
    + do(40406)
    + 'local e=r.GetTrackEnvelopeByName(r.GetTrack(0,2),"Volume") r.InsertEnvelopePoint(e,9,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),.5),0,0,false,false) '
)
# menu -> where to click -> entry -> (check, lua before, lua after or keys)
CASES = {
    "Media item context": {
        "region": {
            "Cut": (num("items", -1),),
            "Copy": (num("items", 1), "", do(42398)),
            "Paste": (num("items", 1), do(40057)),
            "Delete": (both(num("items", -1), num("tracks", 0)),),
            "Select>All Following": (more("sel", 1),),
            "Select>All Following of Same Track": (val("sel", 2),),
            "Select>All Inside Locators": (more("sel", 3), loc(0, 20)),
            "Select>Overlapped Regions": (
                val("sel", 2),
                "r.SetMediaItemPosition(r.GetTrackMediaItem(r.GetTrack(0,2),0),10,true) ",
            ),
            "Select>Muted Regions": (val("item", ""),),
            "Select>Same-Colored Regions": (more("sel", 1),),
            "Select>Select All": (lambda b, a, w: a["sel"] == a["items"],),
            "Select>Deselect All": (val("sel", 0),),
            "Select>Invert Selection": (lambda b, a, w: int(a["sel"]) == int(a["items"]) - 1,),
            "Split at Playhead": (num("items", 1), at(16)),
            "Split at Locators or Marquee": (num("items", 2), loc(15, 17)),
            "Join Regions": (num("items", -1), halves),
            "Repeat": (num("items", 1),),
            "Mute On/Off": (field(MUTE),),
            "Loop On/Off": (field(LEN),),
            "Quantize Regions": (undo("Quantize"),),
            "Transpose>+1 Semitone": (field_is(PITCH, "1.00"),),
            "Transpose>-1 Semitone": (field_is(PITCH, "-1.00"),),
            "Transpose>+12 Semitones": (field_is(PITCH, "12.00"),),
            "Transpose>-12 Semitones": (field_is(PITCH, "-12.00"),),
            "Move>To Playhead": (field(POS),),
            "Move>To Focused Track": (undo("focused track"), tr(5)),
            "Move>Shuffle Left": (undo(""),),
            "Move>Shuffle Right": (undo(""),),
            "Move>Rotate Left": (undo("Rotate"),),
            "Move>Rotate Right": (undo("Rotate"),),
            "Trim>Region Start to Playhead": (both(field(POS), field(LEN)), at(16)),
            "Trim>Region End to Playhead": (field(LEN), at(16)),
            "Trim>Region End to Next Region": (field(LEN),),
            "Trim>Crop Outside Locators or Marquee": (field(LEN), loc(15, 17)),
            "Trim>Remove Overlaps": (
                undo(""),
                "r.SetMediaItemPosition(r.GetTrackMediaItem(r.GetTrack(0,2),0),10,true) ",
            ),
            "Time Stretch>To Locators": (both(field(LEN), field(RATE)), loc(14, 18)),
            "Time Stretch>To Nearest Bar": (
                both(field(LEN), field(RATE)),
                "r.SetMediaItemLength(r.GetSelectedMediaItem(0,0),4.3,true) ",
            ),
            "Bounce Regions in Place...": (win("Bounce Regions in Place"),),
            "Convert>Convert to New Audio File": (num("items", -1), halves),
            "Convert>Convert Loops to Regions": (
                num("items", 1),
                'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LOOP_REGION"),0) ',
            ),
            "Convert>Convert to MIDI Region": (
                undo("Convert to MIDI region"),
                """local E=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_pattern.lua") local q=E.new_pattern(16) E.add_row(q,"note",60).steps={[1]={on=true}} E.write(r.GetActiveTake(r.GetSelectedMediaItem(0,0)),q) """,
            ),
            "MIDI>Separate by Note Pitch": (more("items", 3),),
            "MIDI>Separate by MIDI Channel": (
                num("tracks", 2),
                "r.MIDI_SetNote(r.GetActiveTake(r.GetSelectedMediaItem(0,0)),3,nil,nil,nil,nil,2,nil,nil,false) ",
            ),
            "MIDI>MIDI Transform...": (win("MIDI Transform"),),
            "Folder>Next Take": (field(CUR), two),
            "Folder>Previous Take": (field(CUR), two),
            "Folder>Delete Take": (field_is(TAKES, "2"), two),
            "Folder>Flatten": (field_is(TAKES, "1"), two),
            "Folder>Flatten and Merge": (field_is(TAKES, "1"), two),
            "Folder>Pack Take Folder": (both(num("items", -1), field_is(TAKES, "2")), halves),
            "Folder>Unpack Take Folder to New Tracks": (more("tracks"), two),
            "Name and Color>Rename Regions...": (win("Rename region"),),
            "Name and Color>Name Regions by Track Name": (
                field_is(NAME, "Chill Vocal Sequences"),
                other,
            ),
            "Name and Color>Name Tracks by Region Name": (ch("names"), other),
            "Name and Color>Region Color...": (win("olor"),),
            "Name and Color>Color Regions by Track Color": (field_is(COLOR, "0"), other),
            "Name and Color>Color Tracks by Region Color": (ch("names"), other),
            "Open in Piano Roll": (val("ed40042", "true"),),
            "Open in Score Editor": (val("ed40954", "true"),),
            "Open in Event List": (val("ed40056", "true"),),
            "Region Settings...": (win("Media Item Properties"),),
        },
        "audio region": {
            "Convert>Convert to New Sampler Track...": (win("Convert to New Sampler Track"),),
            "Processing>Normalize Region Gain...": (win("ormaliz"),),
            "Processing>Normalize Again": (undo("ormaliz"),),
            "Processing>Reverse On/Off": (undo("everse"),),
            "Processing>Remove Silence...": (win("split items"),),
            "Processing>Crossfade Overlaps": (
                undo("rossfade"),
                at(7)
                + do(40012)
                + "local j=r.GetTrackMediaItem(r.GetTrack(0,11),1) r.SetMediaItemPosition(j,6,false) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(j,true) r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0,11),0),true) ",
            ),
            "Processing>Open in External Editor": (None,),
            "Move>To Recorded Position": (lambda b, a, w: True,),
        },
    },
    "Track control panel context": {
        "track": (
            T := {
                "New Tracks...": (win("New Tracks"),),
                "New Audio Track": (num("tracks", 1),),
                "New Software Instrument Track": (
                    both(num("tracks", 1), undo("New software instrument")),
                ),
                "New Track with Duplicate Settings": (both(num("tracks", 1), num("items", 0)),),
                "New Track with Duplicate Settings and Content": (
                    both(num("tracks", 1), num("items", 3)),
                ),
                "Delete Track": (both(num("tracks", -1), num("items", -3)),),
                "Create Track Stack": (num("tracks", 1),),
                "Rename Track": (val("track", "Zed"), "", ["shift+z", "e", "d", "Return"]),
                "Assign Track Color...": (win("olor"),),
                "Assign Track Icon...": (win("menu"),),
                "Track Icon by Name": (
                    val("icon", ""),
                    'local t=r.GetTrack(0,2) r.GetSetMediaTrackInfo_String(t,"P_NAME","Kick",true) r.GetSetMediaTrackInfo_String(t,"P_ICON","x.png",true) ',
                ),
                "Hide Selected Tracks": (num("visible", -1),),
                "Unhide All Tracks": (
                    num("visible", 1),
                    'r.SetMediaTrackInfo_Value(r.GetTrack(0,7),"B_SHOWINTCP",0) r.TrackList_AdjustWindows(false) ',
                ),
                "Automation>Show Automation": (ch("env"),),
                "Automation>Read": (val("auto", 1), "r.SetTrackAutomationMode(r.GetTrack(0,2),0) "),
                "Automation>Touch": (val("auto", 2),),
                "Automation>Latch": (val("auto", 4),),
                "Automation>Write": (val("auto", 3),),
                "Automation>Delete Visible Automation": (
                    both(undo("Delete automation"), ch("envs")),
                    line,
                ),
                "Automation>Delete All Automation": (
                    both(undo("Delete automation"), ch("envs")),
                    line,
                ),
                "Freeze>Freeze Track": (undo("reeze"),),
                "Freeze>Unfreeze Track": (undo("nfreeze"), tr(2) + do(41223)),
                "Bounce Track in Place": (num("tracks", 1),),
                "Track Alternatives>New": (
                    both(num("lanes", 1), num("titems", 0), val("laneheard", 0)),
                ),
                "Track Alternatives>Duplicate": (
                    both(num("lanes", 1), num("titems", 3), val("laneheard", 3)),
                ),
                "Track Alternatives>Choose...": (win("menu"), second),
                "Track Alternatives>Next": (both(val("laneheard", 3), num("lanes", 0)), third),
                "Track Alternatives>Previous": (
                    both(val("laneheard", 3), num("lanes", 0)),
                    second,
                ),
                "Track Alternatives>Rename...": (win("Rename track alternative"), second),
                "Track Alternatives>Rename by Region": (
                    both(ch("lanenames"), num("lanes", 0)),
                    tr(2) + alternative % "DUPLICATE",
                ),
                "Track Alternatives>Show or Hide Inactive": (ch("laneshown"), second),
                "Track Alternatives>Delete Active": (
                    both(num("lanes", -1), num("titems", 0)),
                    third,
                ),
                "Track Alternatives>Delete Inactive": (
                    both(less("lanes"), num("titems", -3)),
                    third,
                ),
                "Copy Channel Strip Setting": (
                    lambda b, a, w: a["track"] == "Massive 808 Bass" and a["fx"] == b["fx"],
                    "",
                    do(40286) + 'r.Main_OnCommand(r.NamedCommandLookup("_S&M_COPYFXCHAIN7"),0) ',
                ),
                "Paste Channel Strip Setting": (
                    ch("fx"),
                    tr(1)
                    + 'r.Main_OnCommand(r.NamedCommandLookup("_S&M_COPYFXCHAIN5"),0) '
                    + tr(2),
                ),
                "Group Settings...": (win("rouping"),),
            }
        ),
        "audio track": {
            "Replace or Double Drum Track...": (win("Replace or Double Drum Track"),),
        },
        "stack": {
            "Flatten Track Stack": (num("tracks", -1),),
            "Open Track Stack": (
                val("compact", 0),
                'r.SetMediaTrackInfo_Value(r.GetTrack(0,3),"I_FOLDERCOMPACT",2) ',
            ),
            "Close Track Stack": (val("compact", 2),),
        },
        "mixer strip": {
            k: T[k]
            for k in (
                "Delete Track",
                "New Audio Track",
                "Rename Track",
                "Hide Selected Tracks",
                "Assign Track Color...",
            )
        },
    },
    "Ruler/arrange context": {
        "empty arrange area": {
            "Paste": (num("items", 1), do(40057)),
            "Select All": (lambda b, a, w: a["sel"] == a["items"],),
            "Deselect All": (val("sel", 0),),
            "Create MIDI Region": (num("items", 1),),
            "Import Audio File...": (win("Import"),),
            "Cycle On/Off": (ch("cycle"),),
            "Skip Cycle": (ch("skip"),),
            "Set Locators by Selection and Enable Cycle": (val("loc", "14.000 20.000"),),
            "Zoom to Locators": (ch("view"),),
            "Section Between Locators>Cut Section": (less("len"),),
            "Section Between Locators>Copy Section": (
                lambda b, a, w: a["len"] == b["len"] and a["items"] == b["items"],
            ),
            "Section Between Locators>Insert Section at Playhead": (
                undo("Insert section"),
                'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_COPY_SECTION"),0) ',
            ),
            "Section Between Locators>Insert Silence": (more("len", 0),),
            "Section Between Locators>Repeat Section": (more("len", 0),),
            "Section Between Locators>Split Regions at Locators": (more("items", 0), do(40182)),
        },
        "ruler": {
            "Set Locators by Marker": (ch("loc"), at(17)),
            "Create Marker": (ch("markers"),),
            "Create Marker for Selection": (ch("markers"),),
            "Rename Marker...": (win("arker"), at(8)),
            "Delete Marker": (ch("markers"), at(8)),
            "Marker List...": (val("lists", "1 marker"),),
            "Tempo or Signature Change...": (win("empo"),),
            "Global Tracks>Show All": (shown("42323"),),
            "Global Tracks>Marker Track": (shown("43485"),),
            "Global Tracks>Arrangement Track": (shown("43487"),),
            "Global Tracks>Tempo Track": (ch("41046"),),
            "Ruler Shows>Bars": (val("41916", 1), do(40365)),
            "Ruler Shows>Bars and Beats": (val("40367", 1),),
            "Ruler Shows>Minutes and Seconds": (val("43204" if REAPER >= (7, 56) else "40365", 1),),
            "Ruler Shows>SMPTE Time": (val("40370", 1),),
            "Ruler Shows>Samples": (val("40369", 1),),
        },
    },
    "Empty TCP context": {
        "below the tracks": {
            "New Tracks...": T["New Tracks..."],
            "New Audio Track": T["New Audio Track"],
            "New Software Instrument Track": T["New Software Instrument Track"],
            "Paste": (num("tracks", 1), tr(2) + do(40210)),
            "Unhide All Tracks": T["Unhide All Tracks"],
            "Toggle Hide View": (
                num("visible", 1),
                tr(8) + 'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_HIDE_TRACKS"),0) ',
            ),
            "Show Output Track": (ch("40075"),),
        }
    },
    "Mixer context": {
        "beside the strips": {
            "New Tracks...": T["New Tracks..."],
            "New Audio Track": T["New Audio Track"],
            "New Software Instrument Track": T["New Software Instrument Track"],
            "Show Output Track": (ch("41209"),),
            "Stereo Out at the Right": (ch("40389"),),
            "Show Plug-ins": (ch("40549"),),
            "Show Sends": (ch("40557"),),
            "Show Track Icons": (ch("40903"),),
            "Follow Track Stacks": (val("follow", 0),),
            "Toggle Hide View": (
                num("visible", 1),
                tr(8) + 'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_HIDE_TRACKS"),0) ',
            ),
            "Unhide All Tracks": T["Unhide All Tracks"],
            "Dock Mixer": (ch("40083"),),
            "Show Mixer": (ch("40078"),),
        }
    },
    "Envelope point context": {
        "point": (
            E := {
                "Copy Selected Points": (more("points"), do(40332), at(14) + do(42398)),
                "Cut Selected Points": (val("points", 1), do(40332)),
                "Delete Selected Points": (val("points", 1), do(40332)),
                "Select All Points": (lambda b, a, w: a["psel"] == a["points"] != "0", do(40331)),
                "Select Points Inside Locators": (
                    lambda b, a, w: a["psel"] == "1",
                    do(40331) + loc(8, 10),
                ),
                "Delete Redundant Points": (num("points", REDUNDANT),),
                "Bypass Automation": (ch("act"),),
                "Own Lane": (ch("vis"),),
                "Hide Lane": (ch("vis"),),
            }
        )
        | {
            "Set Value...": (win("nvelope"),),
            "Delete Point": (num("points", -1),),
            **{
                "Curve>" + n: (lambda b, a, w, i=i: f"9.00/1.00/{i}" in a["curve"], do(40331))
                for i, n in enumerate(
                    ("Linear", "Hold", "S-Curve", "Fast Start", "Fast End", "Bezier")
                )
                if i
            }
            | {
                "Curve>Linear": (lambda b, a, w: a["undo"] == "" or "shape" in a["undo"], do(40331))
            },
        }
    },
    "Envelope context": {
        "line": E
        | {"Create Point": (num("points", 1),)}
        | {
            "Curve>" + n: (lambda b, a, w, i=i: f"/{i} " in a["curve"] + " ", do(40331))
            for i, n in enumerate(("Linear", "Hold", "S-Curve", "Fast Start", "Fast End", "Bezier"))
        }
    },
    "MIDI piano roll context": {
        "note": {
            "Cut": (less("nn"),),
            "Copy": (num("nn", 1), at(16), "me(40011)"),
            "Paste": (more("nn"), at(14.1) + "me(40006) me(40010) me(40214) "),
            "Delete": (num("nn", -1),),
            "Select All": (val("nsel", 12),),
            "Select>Highest Notes": (ch("notes"),),
            "Select>Lowest Notes": (ch("notes"),),
            "Select>Notes with Same Pitch": (ch("notes"),),
            "Select>Muted Notes": (val("nsel", 0),),
            "Select>Notes Inside Locators": (ch("notes"),),
            "Select>All Following": (more("nsel", 2),),
            "Select>Deselect All": (val("nsel", 0),),
            "Select>Invert Selection": (val("nsel", 11),),
            "Split Notes at Playhead": (num("nn", 1), at(14.15) + "me(40006) "),
            "Join Notes": (
                num("nn", -1),
                "r.MIDI_InsertNote(r.GetActiveTake(r.GetSelectedMediaItem(0,0)),true,false,600,800,0,51,90,false) me(40006) ",
            ),
            "Mute On/Off": (ch("notes"),),
            "Repeat Notes": (num("nn", 1),),
            "Quantize to Grid": (ch("notes"),),
            "Undo Quantization": (ch("notes"), "me(40469) "),
            "Force Legato": (ch("notes"), "me(40006) "),
            "Humanize...": (win("umanize"),),
            **{
                f"Transpose>{n}": (ch("notes"),)
                for n in ("+1 Semitone", "-1 Semitone", "+12 Semitones", "-12 Semitones")
            },
            "Velocity>+10": (ch("notes"),),
            "Velocity>-10": (ch("notes"),),
            "Event Settings...": (win("ropert"),),
        }
    },
}


def menu_file():
    return I.older_menus(open(OUT + "/reaper-menu.ini", "rb").read(), reaper_version() or (99, 0))


def sections():
    o = {}
    for n, l in I.Menus.split(menu_file()):
        if n in CASES:
            o[n] = [x.rstrip("\n").split("=", 1)[1] for x in l if x.startswith("item_")]
    return o


def tree(items):
    """[(name, sub tree or None)], None for a line"""
    top = []
    st = [top]
    for x in items:
        c, _, t = x.partition(" ")
        if c == "-1":
            st[-1].append(None)
        elif c == "-2":
            n = []
            st[-1].append((t.replace("&", ""), n))
            st.append(n)
        elif c == "-3":
            st.pop()
        else:
            st[-1].append((t.replace("&", ""), None))
    return top


def paths(t, pre=""):
    return [
        q
        for x in t
        if x and x[0] != "REAPER"
        for q in (paths(x[1], pre + x[0] + ">") if x[1] is not None else [pre + x[0]])
    ]


def wins(r):
    for _ in range(5):
        try:
            return eval(r.windows())
        # a window closed while the list was made
        except SyntaxError:
            time.sleep(0.1)
    return []


class Mouse:
    # here no answer is normal: a modal window
    def __init__(s, r):
        s.r = r
        s.k = Keys(r.d)
        r.patience = 20

    def menus(s):
        """{window: (x, y, width, height)} of the open menus"""
        o = {}
        for i, n in wins(s.r):
            if n == "menu":
                t = subprocess.run(
                    ["xwininfo", "-id", str(i)], env=s.r.env, capture_output=True, text=True
                ).stdout
                q = [
                    re.search(q + r":\s+(-?\d+)", t)
                    for q in ("left X", "left Y", "Width", "Height")
                ]
                # else it was closed in this moment
                if all(q):
                    o[i] = [int(x[1]) for x in q]
        return o

    def right(s, x, y):
        s.k.move(x, y)
        time.sleep(0.25)
        s.k.button(3, 1)
        time.sleep(0.06)
        s.k.button(3, 0)
        return wait(s.menus, 3)

    def choose(s, t, path):
        """clicks the entry with the mouse, opens submenus on the way"""
        old = {}
        for n in path.split(">"):
            m = {
                i: g
                for i, g in (
                    wait(lambda: {i: g for i, g in s.menus().items() if i not in old}, 3) or {}
                ).items()
            }
            if len(m) != 1:
                return False
            # an older REAPER may take another font
            ((i, (x, y, w, h)),) = m.items()
            old[i] = 1
            j = next(j for j, e in enumerate(t) if e and e[0] == n)
            row, odd = divmod(h - 2 * EDGE - LINE * t.count(None), len(t) - t.count(None))
            row = ROW if odd or not 17 < row < 24 else row
            y += EDGE + sum(LINE if e is None else row for e in t[:j]) + row // 2
            s.k.move(x + 40, y)
            time.sleep(0.15)
            s.k.button(1, 1)
            time.sleep(0.05)
            s.k.button(1, 0)
            time.sleep(0.15)
            t = t[j][1]
        return wait(lambda: not set(old) & set(s.menus()), 3)


def main(v, only="", entry=""):
    old_one = (reaper_version() or (99, 0)) < max(x[0] for x in I.NEW.values())
    rep = Report(f"right-click menus {v}")
    n = I.VARIANTS[v]
    menu = sections()
    theme = (
        f"{OUT}/{n}.ReaperThemeZip"
        if os.path.exists(f"{OUT}/{n}.ReaperThemeZip")
        else f"{ROOT}/dist/ColorThemes/{n}.ReaperThemeZip"
    )
    ini = {a: b for a, b, how, _ in I.PREFS if a[0] != "[" and "-" not in how}
    # a low mixer: below the twelve tracks there has to be an empty place to click at
    ini.update(custommenu=12, undomaxmem=256, dockheight=80)
    fs = {
        **files(v),
        "reaper-menu.ini": menu_file(),
        "Data/toolbar_icons": ROOT + "/" + I.ICONS[v],
        f"ColorThemes/{n}.ReaperThemeZip": theme,
        "Data/track_icons": ROOT + "/dist/track_icons",
        "libSwell-user.colortheme": f"{OUT}/libSwell-{v}.colortheme"
        if os.path.exists(f"{OUT}/libSwell-{v}.colortheme")
        else f"{ROOT}/dist/libSwell-{v}.colortheme",
        "reaper-mouse.ini": "\n".join(f"[{c}]\n{a}={b}" for c, a, b, _ in I.mouse()).encode(),
    }
    with lab(0, files=fs, sws=True, ini=ini) as r:
        r.lua(
            f'reaper.OpenColorThemeFile("{r.dir}/ColorThemes/{n}.ReaperThemeZip") reaper.ThemeLayout_RefreshAll()'
        )
        r.scene()
        m = Mouse(r)
        base = 'local r=reaper r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/%s.rpp",0) '
        r.lua(base % "plain")
        r.lua(
            "local r=reaper "
            + tr(11)
            + do(40406)
            + 'local e=r.GetTrackEnvelopeByName(r.GetTrack(0,11),"Volume") r.DeleteEnvelopePointRange(e,-1,999) for _,t in ipairs{0,9} do r.InsertEnvelopePoint(e,t,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),1),0,0,false) end r.UpdateArrange() '
            + (base % "points")[15:]
        )

        def state():
            return dict(l.split("=", 1) for l in r.lua(STATE).split("\n"))

        def home(name):
            r.lua(
                'local r=reaper local e=r.MIDIEditor_GetActive() if e then r.MIDIEditor_OnCommand(e,2) end r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/%s.rpp") for k,w in pairs{[40078]=1,[40083]=1,[41209]=1,[42323]=%d} do if r.GetToggleCommandState(k)~=w then r.Main_OnCommand(k,0) end end r.GetSet_ArrangeView2(0,true,0,0,0,26) r.SetCursorContext(1,nil)'
                % (name, lanes)
            )

        lanes = int(r.lua("return reaper.GetToggleCommandState(42323)"))

        def spot(w):
            """screen position of the thing to click"""
            # an older REAPER does not know I_TCPSCREENY
            geo = r.lua(
                'local r=reaper local top=60 while top<900 and not select(2,r.GetThingFromPoint(1300,top)):match("^arrange") do top=top+1 end local function y(i) local t=r.GetTrack(0,i) local v=function(k) return math.floor(r.GetMediaTrackInfo_Value(t,k)) end local s=v"I_TCPSCREENY" return s~=0 and s or top+v"I_TCPY" end local _,l,t,R,b=0,0,0,0,0 return y(2).." "..y(3).." "..y(11)..""'
            ).split()
            y = [int(q) for q in geo]
            # the name at the lower end: below it an older REAPER has the tab of the dock
            strip = w == "mixer strip" and int(
                r.lua(
                    'for y=1079,900,-1 do if select(2,reaper.GetThingFromPoint(188,y)):match("^mcp") then return y-5 end end return 1070'
                )
            )
            if w in ("point", "line"):
                vol = [
                    int(q)
                    for q in r.lua(
                        'return table.concat({reaper.ColorFromNative(reaper.GetThemeColor("col_env1",0))}," ")'
                    ).split()
                ]
                p = r.dir + "/s.png"
                r.shot(p)
                PICS and r.shot(PICS + "/spot.png")
                from PIL import Image

                # not a fixed zoom: a browser that an entry before has opened makes the picture
                # narrower
                im = Image.open(p).convert("RGB")
                at, zoom = map(
                    float,
                    r.lua(
                        'return (reaper.GetSet_ArrangeView2(0,false,0,0,0,0)).. " "..reaper.GetHZoomLevel()'
                    ).split(),
                )
                px = lambda t: 418 + round((t - at) * zoom)
                x = px(9 if w == "point" else 11.5)
                q = [
                    j
                    for j in range(y[2] + 45, min(y[2] + 140, im.size[1]))
                    if sum(abs(a - b) for a, b in zip(im.getpixel((px(11.5), j)), vol)) < 90
                ]
                return x, q[len(q) // 2]
            if w == "note":
                from PIL import Image

                p = r.dir + "/s.png"
                r.shot(p)
                im = Image.open(p).convert("RGB")
                run = 0
                for j in range(125, 250, 4):
                    for i in range(170, 1030):
                        q = im.getpixel((i, j))
                        run = run + 1 if max(q) - min(q) > 90 else 0
                        if run == 25:
                            return i - 8, j
                PICS and r.shot(f"{PICS}/nonote.png")
                raise RuntimeError("no note in the picture of the piano roll")
            return {
                "region": (1300, y[0] + 30),
                "audio region": (800, y[2] + 40),
                "track": (200, y[0] + 9),
                "audio track": (200, y[2] + 9),
                "stack": (200, y[1] + 9),
                "mixer strip": (188, strip),
                "empty arrange area": (1500, 830),
                "ruler": (1250, 155),
                "below the tracks": (300, 800),
                "beside the strips": (1400, 1000),
            }[w]

        for name, where in CASES.items():
            if not re.search(only, name):
                continue
            # what an older REAPER does not know is left out, tests/check_menus.py lab looks at that
            t = tree(menu[name])
            done = {e for c in where.values() for e in c}
            there = set(paths(t))
            rep.check(
                f"{name}: every entry has a test",
                there == done or old_one and there < done,
                there ^ done,
            )
            for w, cases in where.items():
                notespot = None
                for e, (good, *x) in cases.items():
                    if not re.search(entry, e) or e not in there:
                        continue
                    before, after = (x + ["", ""])[:2]
                    env = "nvelope" in name
                    home("points" if env else "plain")
                    if w == "audio region":
                        r.lua(
                            "local r=reaper r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0,11),0),true)"
                        )
                    if env:
                        r.lua(
                            'local r=reaper r.SetCursorContext(2,r.GetTrackEnvelopeByName(r.GetTrack(0,11),"Volume"))'
                        )
                    # an entry before may have left the event list
                    if w == "note":
                        r.lua("reaper.Main_OnCommand(40153,0)")
                        wait(lambda: "MIDI take" in r.windows())
                        r.lua("reaper.MIDIEditor_OnCommand(reaper.MIDIEditor_GetActive(),40042)")
                        time.sleep(0.4)
                    if w == "note" and not notespot:
                        notespot = spot(w)
                    if w == "stack":
                        r.lua("local r=reaper " + tr(3))
                    if before:
                        r.lua(
                            "local r=reaper local function me(n) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),n) end "
                            + before
                            + " r.UpdateArrange()"
                        )
                    time.sleep(0.15)
                    xy = notespot if w == "note" else spot(w)
                    b = state()
                    old = {i for i, _ in wins(r)}
                    if not m.right(*xy):
                        PICS and r.shot(f"{PICS}/fail.png")
                        rep.check(f"{name}, {w}: {e}: the menu opens", 0, (xy, r.windows()))
                        continue
                    if PICS and e == next(iter(cases)):
                        r.shot(f"{PICS}/{v}-{w.replace(' ', '-')}.png")
                    can = m.choose(t, e)
                    if good is None:
                        rep.check(f"{name}, {w}: {e}: is grey, no editor is set", not can)
                        r.xkey(*["Escape"] * 4)
                        continue
                    if not rep.check(f"{name}, {w}: {e}: can be clicked", can):
                        r.xkey(*["Escape"] * 4)
                        continue
                    time.sleep(0.35)
                    new = [(i, q) for i, q in wins(r) if i not in old and q]
                    if isinstance(after, list):
                        r.xkey(*after)
                    try:
                        if after and not isinstance(after, list):
                            r.lua(
                                "local r=reaper local function me(n) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),n) end "
                                + after
                            )
                        a = state()
                    # a modal window: only its title can be looked at
                    except TimeoutError:
                        a = b
                    for _ in range(8):  # rendering takes a moment
                        try:
                            ok = good(b, a, [q for _, q in new])
                        except (KeyError, IndexError, ValueError):
                            ok = False
                        if ok:
                            break
                        time.sleep(0.7)
                        try:
                            a = state()
                        except TimeoutError:
                            break
                    rep.check(
                        f"{name}, {w}: {e}",
                        ok,
                        (
                            b.get("undo"),
                            a.get("undo"),
                            new,
                            {
                                k: (b.get(k), a.get(k))
                                for k in set(a) | set(b)
                                if a.get(k) != b.get(k) and k not in ("all", "names", "undo")
                            },
                        ),
                    )
                    for i, q in new[::-1]:
                        if "EVALUATION" not in q and "MIDI take" not in q:
                            r.xkey("focus:" + q, "Escape", "sleep:0.1")
    return rep.end()


if __name__ == "__main__":
    sys.exit(main((sys.argv[1:] or ["dark13"])[0], *sys.argv[2:4]))
