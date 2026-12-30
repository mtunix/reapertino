#!/usr/bin/env python3
"""The timing test for Live Loops: who can start loops on the bar, repeat them and change between them without a gap?

  python3 lab/live_loops.py effect rounds preview items            one short run each
  python3 lab/live_loops.py effect --minutes 4 --block 2048 --busy --stall 1.5

Ways: effect    effects/reapertino_live_loops.jsfx, the sound comes from an effect of ours on the track
      preview   the preview of the SWS extension that repeats by itself (B_LOOP), begun on the bar line
      rounds    the same, but one preview for each round, as the Loop Browser does it beside the playing project
      items     regions that a script writes into the arrangement shortly before their bar

No sound card is needed. Each cell is a file in which every sample says who it is: left the number of the cell, right its place in the
file. The tracks are recorded while the project plays, together with a track with an ordinary looped region of the same kind (the project's own playing).
So for each recorded sample it is known which sample of which cell was heard at which place of the project, and which one was due.

The tracks are not recorded themselves but by others that listen to them: REAPER does not work ahead on a track that records.
"""

import argparse
import array
import json
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lab import Lab

RATE = 48000
BPM = 120
BAR = 4 * 60 * RATE // BPM  # samples
STEP = 1 << 18  # the right side counts in steps of 1/STEP
CELLS = 16
REFERENCE = 15
FADE = 200  # samples around a change that may be anything: a short fade
EFFECT = "reapertino_live_loops.jsfx"


def cell_file(cell, samples):
    """a WAV file of 32 bit floats that says in each sample where it comes from"""
    data = array.array("f")
    for i in range(samples):
        data.append(cell / CELLS)
        data.append((i + 1) / STEP)
    body = data.tobytes()
    form = struct.pack("<HHIIHH", 3, 2, RATE, RATE * 8, 8, 32)
    head = b"RIFF" + struct.pack("<I", 36 + len(body)) + b"WAVEfmt " + struct.pack("<I", 16)
    return head + form + b"data" + struct.pack("<I", len(body)) + body


# Runs inside REAPER: the project, and one driver for each way. WAY.change(track number, cell, bar) is called some time before the bar.
SETUP = r"""
local r = reaper
WAY_NAME, TRACKS, FILES, BUSY, STALL = "%(way)s", %(tracks)d, "%(files)s", %(busy)s, %(stall)f
r.SetCurrentBPM(0, %(bpm)d, false)
r.GetSetProjectInfo_String(0, "RECORD_PATH", "%(out)s", true)
TRACK, RECORDER = {}, {}
local function new_track(name)
  local i = r.CountTracks(0)
  r.InsertTrackAtIndex(i, false)
  local track = r.GetTrack(0, i)
  r.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
  return track
end
function PUT(track, cell, from, to)
  local item = r.AddMediaItemToTrack(track)
  local take = r.AddTakeToMediaItem(item)
  r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile(FILES .. cell .. ".wav"))
  for name, value in pairs({ B_LOOPSRC = 1, D_POSITION = from, D_LENGTH = to - from, D_FADEINLEN = 0, D_FADEOUTLEN = 0, D_FADEINLEN_AUTO = -1, D_FADEOUTLEN_AUTO = -1 }) do
    r.SetMediaItemInfo_Value(item, name, value)
  end
  return item
end
for i = 0, TRACKS do
  TRACK[i] = new_track(i == 0 and "reference" or "cells " .. i)
end
PUT(TRACK[0], %(reference)d, 0, 3600)
for i = 0, TRACKS do
  RECORDER[i] = new_track("recorder " .. i)
  r.CreateTrackSend(TRACK[i], RECORDER[i])
  r.SetMediaTrackInfo_Value(TRACK[i], "B_MAINSEND", 0)
  r.SetMediaTrackInfo_Value(RECORDER[i], "I_RECMODE", 1)
  r.SetMediaTrackInfo_Value(RECORDER[i], "I_RECMON", 0)
  r.SetMediaTrackInfo_Value(RECORDER[i], "I_RECARM", 1)
end
if BUSY then
  -- 24 tracks with a sound and four effects each, that nobody records
  for i = 1, 24 do
    local track = new_track("busy " .. i)
    PUT(track, REFERENCE or %(reference)d, 0, 3600)
    for _, name in ipairs({ "ReaEQ (Cockos)", "ReaComp (Cockos)", "ReaVerbate (Cockos)", "ReaPitch (Cockos)" }) do
      r.TrackFX_AddByName(track, name, false, -1)
    end
  end
end
function BAR_TIME(bar) return r.TimeMap2_beatsToTime(0, 0, bar) end
function BAR_NOW() local _, bar = r.TimeMap2_timeToBeats(0, r.GetPlayPosition2()) return bar end

local ways = {}

-- ---- preview: one that repeats
local playing = {}
local function voice(track, cell, loop)
  local source = r.PCM_Source_CreateFromFile(FILES .. cell .. ".wav")
  local handle = r.CF_CreatePreview(source)
  r.PCM_Source_Destroy(source)
  r.CF_Preview_SetOutputTrack(handle, 0, TRACK[track])
  r.CF_Preview_SetValue(handle, "B_LOOP", loop and 1 or 0)
  r.CF_Preview_SetValue(handle, "D_MEASUREALIGN", 1)
  r.CF_Preview_Play(handle)
  return handle
end
ways.preview = {
  change = function(track, cell, bar)
    playing[track] = { old = (playing[track] or {}).new, new = voice(track, cell, true), bar = bar }
  end,
  -- the old one can only be stopped by hand, when the script sees that the bar has begun
  watch = function()
    for _, state in pairs(playing) do
      if state.old and BAR_NOW() >= state.bar then
        r.CF_Preview_Stop(state.old)
        state.old = nil
      end
    end
  end,
}

-- ---- rounds: one preview for each bar, made ready in the middle of the bar before
local cell_of, next_change, ready_bar = {}, {}, -1
ways.rounds = {
  change = function(track, cell, bar) next_change[track] = { cell = cell, bar = bar } end,
  watch = function()
    local beat, bar = r.TimeMap2_timeToBeats(0, r.GetPlayPosition2())
    if beat < 2.8 or ready_bar > bar then return end
    ready_bar = bar + 1
    for track = 1, TRACKS do
      local change = next_change[track]
      if change and change.bar <= bar + 1 then
        cell_of[track], next_change[track] = change.cell, nil
      end
      if cell_of[track] then voice(track, cell_of[track], false) end
    end
  end,
}

-- ---- items: regions in the arrangement
local item_of = {}
ways.items = {
  change = function(track, cell, bar)
    local at, old = BAR_TIME(bar), item_of[track]
    if old then
      r.SetMediaItemInfo_Value(old, "D_LENGTH", at - r.GetMediaItemInfo_Value(old, "D_POSITION"))
    end
    item_of[track] = PUT(TRACK[track], cell, at, at + 600)
    r.UpdateTimeline()
  end,
  watch = function() end,
}

-- ---- effect
local FIRST, SIZE = 512, 512
local loads, orders = {}, 0
-- each effect takes a number of its own and shows it as its only parameter
function place(track)
  return FIRST + math.floor(r.TrackFX_GetParam(TRACK[track], 0, 0) + 0.5) * SIZE
end
ways.effect = {
  prepare = function()
    r.gmem_attach("reapertino_live_loops")
    for track = 1, TRACKS do
      local fx = r.TrackFX_AddByName(TRACK[track], "JS:ReaPertino/%(effect)s", false, -1000)
      assert(fx == 0, "the effect is missing")
      r.TrackFX_SetOpen(TRACK[track], fx, false)
      loads[track] = {}
    end
  end,
  change = function(track, cell, bar)
    local at, path = place(track), FILES .. cell .. ".wav"
    r.gmem_write(at + 128, #path)
    for i = 1, #path do r.gmem_write(at + 128 + i, path:byte(i)) end
    r.gmem_write(at + 4, cell)
    r.gmem_write(at + 5, 4)
    orders = orders + 1
    r.gmem_write(at + 3, orders)
    loads[track] = { id = orders, cell = cell, bar = bar }
  end,
  -- the order is given when the sound is there
  watch = function()
    for track, load in pairs(loads) do
      local at = place(track)
      if load.id and r.gmem_read(at + 21) == load.id then
        assert(r.gmem_read(at + 22) == 1, "not loaded: " .. r.gmem_read(at + 22))
        orders = orders + 1
        r.gmem_write(at + 1, load.cell)
        r.gmem_write(at + 2, load.bar * 4)
        r.gmem_write(at, orders)
        load.id = nil
      end
    end
  end,
}
WAY = ways[WAY_NAME]
if WAY.prepare then WAY.prepare() end

-- PLAN: {track, cell, bar}. A change is asked for in the bar before, somewhere in its first half
PLAN = %(plan)s
local step, last_stall, has_begun = 1, 0, false
local function run()
  -- in the first moments REAPER still tells the place of a clock that ran while it stood still
  has_begun = has_begun or r.GetPlayState() & 1 == 1 and r.GetPlayPosition2() < 1
  if has_begun then
    local beat, bar = r.TimeMap2_timeToBeats(0, r.GetPlayPosition2())
    while PLAN[step] and PLAN[step][3] <= bar + 1 and (beat >= PLAN[step][4] or PLAN[step][3] <= bar) do
      WAY.change(table.unpack(PLAN[step]))
      step = step + 1
    end
    WAY.watch()
    -- a panel that takes its time, or a window of a plug-in that stops everything
    if STALL > 0 then
      local now = r.time_precise()
      if now > last_stall + 2 * STALL + 0.4 then
        while r.time_precise() < now + STALL do end
        last_stall = now
      end
    end
  end
  r.defer(run)
end
run()
return 1
"""


def recorded(path):
    """a WAV file of 24 bits -> left as numbers of cells, right as places in the file, both None where nobody spoke clearly"""
    with open(path, "rb") as file:
        data = file.read()
    at, form, body = 12, None, None
    while at + 8 <= len(data):
        name, size = data[at : at + 4], struct.unpack("<I", data[at + 4 : at + 8])[0]
        if name == b"fmt ":
            form = struct.unpack("<HHIIHH", data[at + 8 : at + 24])
        if name == b"data":
            body = memoryview(data)[at + 8 : at + 8 + size]
        at += 8 + size + (size & 1)
    assert form[1] == 2 and form[2] == RATE and form[5] == 24, form
    # 24 bits as the upper part of 32
    count = len(body) // 6
    wide = bytearray(count * 8)
    for byte in range(3):
        wide[1 + byte :: 8] = body[byte : count * 6 : 6]
        wide[5 + byte :: 8] = body[3 + byte : count * 6 : 6]
    values = array.array("i")
    values.frombytes(bytes(wide))
    return values[0::2], values[1::2]


LEFT_UNIT = (1 << 31) // CELLS
RIGHT_UNIT = (1 << 31) // STEP
HALF_STEP = RIGHT_UNIT // 2


def cell_at(left, i):
    """number of the cell, 0 when it is silent, None when it is something in between"""
    cell = (left[i] + LEFT_UNIT // 2) // LEFT_UNIT
    return cell if abs(left[i] - cell * LEFT_UNIT) < RIGHT_UNIT else None


def judge(files, plan):
    """compares each track with what was due. -> numbers for the table"""
    left, right = recorded(files[0])
    # where the project was at each recorded sample: from the ordinary region
    first = next(i for i in range(len(left)) if cell_at(left, i) == REFERENCE)
    offset = (right[first] + RIGHT_UNIT // 2) // RIGHT_UNIT - 1 - first
    slips = 0
    for i in range(first, len(left), 997):
        place = (right[i] + RIGHT_UNIT // 2) // RIGHT_UNIT - 1
        slips += left[i] != 0 and (i + offset - place) % BAR != 0
    result = {
        "seconds": round(len(left) / RATE, 1),
        "project slips": slips,
        "changes": [],
        "wrong": 0,
        "rounds": 0,
        "seams": 0,
    }
    for number, path in enumerate(files[1:], 1):
        left, right = recorded(path)
        changes = [p for p in plan if p[0] == number and p[2] * BAR - offset < len(left)]
        for i, (_, cell, bar, _) in enumerate(changes):
            if bar * BAR - offset >= len(left) - BAR:
                break
            start = bar * BAR - offset
            end = (
                changes[i + 1][2] * BAR - offset if i + 1 < len(changes) else len(left) - RATE // 10
            )
            before = changes[i - 1][1] if i else 0
            # how far is it beside its place, in the middle of its first bar?
            middle = start + BAR // 2
            shift = None
            if cell_at(left, middle) == cell:
                place = (right[middle] + RIGHT_UNIT // 2) // RIGHT_UNIT - 1
                shift = (place - BAR // 2 + BAR // 2) % BAR - BAR // 2
            # samples around the bar line on which nobody or both are heard
            silent = both = 0
            for k in range(max(0, start - BAR // 4), start + BAR // 4):
                cell_here = cell_at(left, k)
                silent += cell_here == 0 and (k >= start or before != 0)
                both += cell_here == before + cell and before != 0
            result["changes"].append((shift, silent, both))
            # each sample from the change on: is it the one that was due?
            due_left = cell * LEFT_UNIT
            for k in range(start + FADE, end - FADE):
                due = ((k - start + (shift or 0)) % BAR + 1) * RIGHT_UNIT
                if abs(right[k] - due) > HALF_STEP or abs(left[k] - due_left) > RIGHT_UNIT:
                    result["wrong"] += 1
            result["rounds"] += (end - start) // BAR
    return result


def run(way, options, display):
    rng = random.Random(options.seed)
    bars = max(8, round(options.minutes * 60 * RATE / BAR))
    plan = []
    for bar in range(2, bars - 1, options.every):
        for track in range(1, options.tracks + 1):
            old = [p[1] for p in plan if p[0] == track]
            cell = rng.choice([c for c in range(1, 8) if c not in old[-1:]])
            plan.append((track, cell, bar, round(rng.uniform(0.1, 2.0), 2)))
    plan.sort(key=lambda p: (p[2], p[3]))
    ini = {"linux_audio_bsize": options.block, "linux_audio_srate": RATE, "linux_audio_bufs": 2}
    with Lab(display, ini=ini, sws=True) as r:
        r.close_about()
        for cell in (*range(1, 8), REFERENCE):
            r.put(f"cells/{cell}.wav", cell_file(cell, BAR))
        r.put("Effects/ReaPertino/" + EFFECT, os.path.dirname(HERE) + "/effects/" + EFFECT)
        text = SETUP % {
            "way": way, "tracks": options.tracks, "files": r.dir + "/cells/", "out": r.dir + "/recorded", "bpm": BPM,
            "busy": str(options.busy).lower(), "stall": options.stall, "reference": REFERENCE, "effect": EFFECT,
            "plan": "{" + ",".join("{%d,%d,%d,%.2f}" % p for p in plan) + "}",
        }  # fmt: skip
        r.lua(text, timeout=60)
        time.sleep(1)
        block = r.lua('local _, v = reaper.GetAudioDeviceInfo("BSIZE", "") return v')
        r.lua("reaper.Main_OnCommand(1013, 0)")
        time.sleep(options.minutes * 60 + 1)
        r.lua("reaper.Main_OnCommand(40667, 0)", timeout=60)
        time.sleep(1)
        files = r.lua(
            """local t = {} for i = 0, TRACKS do local item = reaper.GetTrackMediaItem(RECORDER[i], 0)
            t[#t + 1] = item and reaper.GetMediaSourceFileName(reaper.GetMediaItemTake_Source(reaper.GetActiveTake(item))) or "" end return table.concat(t, "\\n")"""
        ).split("\n")
        result = judge(files, plan)
        result["late orders"] = way == "effect" and r.lua(
            "local n = 0 for i = 1, TRACKS do n = n + reaper.gmem_read(place(i) + 24) end return math.floor(n)"
        )
    result.update(way=way, block=int(block))
    return result


def show(result):
    changes = result["changes"]
    shifts = [c[0] for c in changes]
    known = [s for s in shifts if s is not None]
    milliseconds = lambda samples: f"{samples * 1000 / RATE:.2f} ms"
    print(
        f"{result['way']:8} block {result['block']:5}  {result['seconds']} s, {len(changes)} changes, {result['rounds']} rounds\n"
        f"    beside its place at a change: {min(known, default=0)} to {max(known, default=0)} samples, {shifts.count(None)} not there after half a bar\n"
        f"    silent at the change: at most {milliseconds(max((c[1] for c in changes), default=0))}, both heard: at most {milliseconds(max((c[2] for c in changes), default=0))}\n"
        f"    samples that are not the next one of their cell, away from changes: {result['wrong']}\n"
        f"    the project itself slipped {result['project slips']} times"
        + (
            f", orders that came too late: {result['late orders']}" if result["late orders"] else ""
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("ways", nargs="+", choices=("effect", "preview", "rounds", "items"))
    parser.add_argument("--minutes", type=float, default=0.5)
    parser.add_argument("--block", type=int, default=512, help="samples of the audio buffer")
    parser.add_argument("--tracks", type=int, default=3)
    parser.add_argument("--every", type=int, default=3, help="bars from one change to the next")
    parser.add_argument("--busy", action="store_true", help="24 more tracks with effects")
    parser.add_argument(
        "--stall",
        type=float,
        default=0,
        help="seconds for which the script stands still again and again",
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument(
        "--display", type=int, default=int(os.environ.get("REAPERTINO_TEST_DISPLAY", "160"))
    )
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()
    for way in options.ways:
        result = run(way, options, options.display)
        print(json.dumps(result)) if options.json else show(result)


if __name__ == "__main__":
    main()
