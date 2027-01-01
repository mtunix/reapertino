"""Renders the open project of a test REAPER into a file, and reads the samples of audio files.

  from rendering import PROJECT, TIME_SELECTION, Sound, render, render_file
  sound = render(r, (0, 4.5))                            # seconds of the project, or numbers in Lua: (0, "Q(4)")
  sound = render(r, PROJECT, rate=44100, channels=1, form="wav16")
  sound.channels[0][:100], sound.rate                    # samples from -1 to 1
  path = render_file(r, TIME_SELECTION, form="flac")     # only the file, also in formats that Sound cannot read

Every setting of REAPER's render dialog that matters is set for the one render, and afterwards the project
has its own ones again. What REAPER gives for it:
  - It comes back from the action when the file is whole (60 s in each format), only the window takes a
    moment longer to close.
  - It keeps the peaks of a file that is overwritten, so each file gets a new name. The one before is
    deleted: 64 bits need much room.
  - It goes on for some blocks behind the end, how many depends on the computer. They are not in the file, but
    a plug-in that remembers what it was given has them too."""

import functools
import itertools
import os
import shutil
import struct
from array import array

from common import wait

# File: Render project, using the most recent render settings, auto-close render dialog
ACTION_RENDER = 42230
# what is rendered, in place of two times: REAPER's numbers for RENDER_BOUNDSFLAG
PROJECT, TIME_SELECTION = 1, 2
TWO_TIMES = 0
# RENDER_FORMAT. WAV up to 24 bits has whole numbers, above it floating point
FORMS = {
    "wav16": "ZXZhdxAAAA==",
    "wav24": "ZXZhdxgAAA==",
    "wav32": "ZXZhdyAAAA==",
    "wav64": "ZXZhd0AAAA==",
    "flac": "Y2FsZhAAAAAFAAAA",
    "mp3": "bDNwbUABAAABAAAACgAAAP////8EAAAAQAEAAAAAAAA=",
    "ogg": "dmdnbwAAAD8AgAAAAIAAAAAgAAAAAAEAAA==",
}
numbers = itertools.count(1)


def render_file(r, span, rate=48000, channels=2, form="wav24", before=""):
    """the path of the file, which stays until the next render. span: (from, to), PROJECT or TIME_SELECTION. before: Lua that runs right before the render"""
    folder = r.dir + "/rendered"
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    name = f"render {next(numbers)}"
    path = f"{folder}/{name}." + ("wav" if form.startswith("wav") else form)
    bounds, (start, end) = (span, (0, 0)) if isinstance(span, int) else (TWO_TIMES, span)
    r.lua(
        f"""local r=reaper {before}
        local function set(all) local old={{}} for k,v in pairs(all) do
          if type(v)=="string" then old[k]=select(2,r.GetSetProjectInfo_String(0,k,"",false)) r.GetSetProjectInfo_String(0,k,v,true)
          else old[k]=r.GetSetProjectInfo(0,k,0,false) r.GetSetProjectInfo(0,k,v,true) end end return old end
        local old=set{{RENDER_SETTINGS=0,RENDER_BOUNDSFLAG={bounds},RENDER_STARTPOS={start},RENDER_ENDPOS={end},RENDER_SRATE={rate},RENDER_CHANNELS={channels},
          RENDER_ADDTOPROJ=0,RENDER_TAILFLAG=0,RENDER_TAILMS=0,RENDER_NORMALIZE=0,RENDER_DITHER=0,
          RENDER_FILE=[[{folder}]],RENDER_PATTERN="{name}",RENDER_FORMAT="{FORMS[form]}"}}
        r.Main_OnCommand({ACTION_RENDER},0) set(old)""",
        timeout=120,
    )
    is_closed = wait(lambda: "'Rendering" not in str(r.windows()), 30)
    if not os.path.exists(path):
        raise RuntimeError("nothing was rendered: " + str(r.windows()))
    if not is_closed:
        raise RuntimeError("the render window stays open: " + str(r.windows()))
    return path


def render(r, span, rate=48000, channels=2, form="wav24", before=""):
    """the same as a Sound"""
    return Sound(render_file(r, span, rate, channels, form, before))


class Sound:
    """a WAV file of 16, 24, 32 or 64 bits.
    rate, bits, count: samples in a second, bits of each, channels
    frames, seconds: how long it is, frames are samples of one channel
    data: the samples as bytes, as they stand in the file"""

    def __init__(s, path):
        with open(path, "rb") as f:
            file = f.read()
        at, form, s.data = 12, None, None
        while at + 8 <= len(file) and s.data is None:
            name, size = struct.unpack("<4sI", file[at : at + 8])
            body = file[at + 8 : at + 8 + size]
            if name == b"fmt ":
                form = body
            elif name == b"data":
                s.data = body
            at += 8 + size + size % 2
        if file[:4] != b"RIFF" or form is None or s.data is None or len(body) < size:
            raise ValueError(f"{path} is no whole WAV file")
        kind, s.count, s.rate, _, _, s.bits = struct.unpack("<HHIIHH", form[:16])
        if kind == 0xFFFE:  # the real one stands further behind
            kind = struct.unpack("<H", form[24:26])[0]
        s.has_point = kind == 3
        s.frames = len(s.data) // (s.count * s.bits // 8)
        s.seconds = s.frames / s.rate

    @functools.cached_property
    def channels(s):
        """a list of samples from -1 to 1 for each channel, exactly as in the file"""
        data = s.data[: s.frames * s.count * s.bits // 8]
        if s.has_point:
            values = array("f" if s.bits == 32 else "d", data)
            return [array("d", values[c :: s.count]) for c in range(s.count)]
        if s.bits == 24:
            # as the upper part of 32 bits
            wide = bytearray(len(data) // 3 * 4)
            for i in range(3):
                wide[i + 1 :: 4] = data[i::3]
            data = bytes(wide)
        values = array("h" if s.bits == 16 else "i", data)
        full = 2 ** (8 * values.itemsize - 1)
        return [array("d", [v / full for v in values[c :: s.count]]) for c in range(s.count)]
