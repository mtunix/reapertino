#!/usr/bin/env python3
"""Pictures and films for the website, taken from a real REAPER with a real project (lab/song.lua):

  python3 lab/pictures.py OUT [names]        names: see PICTURES at the end, without them all

Double resolution (screen 3840x2160, REAPER at 200 %). Needs a finished build (build.py) and, for
the synths in the project, the free plug-ins in ~/.vst3 (without them ReaSynth takes their place).
site/make.py makes the files of the website out of these.
"""

import array
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT + "/tests", HERE]

from common import Keys, installed, lab  # noqa: E402

RATE = 16000  # of the sounds that are made here
BAR = 60 / 118 * 4  # seconds, as in song.lua
SYNTHS = ["Surge XT", "Dexed", "Vital", "Odin2", "Six Sines"]

SCALE = 2
WIDTH, HEIGHT = 1920 * SCALE, 1080 * SCALE
MENU_BAR = 34  # is cut off
WITHOUT_MENU_BAR = f"{WIDTH}x{HEIGHT - MENU_BAR}+0+{MENU_BAR}"
DOCK = 398  # height of the panels at the bottom
LOW_DOCK = 300

BUILD_MISSING_PEAKS = 40047
UNSELECT_ALL_TRACKS = 40297
MIDI_ZOOM_IN_VERTICALLY = 40111


# ---------------- Sounds ----------------


def save_sound(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    loudest = max(1e-9, max(map(abs, samples)))
    factor = 26000 / loudest
    with wave.open(path, "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(array.array("h", (int(x * factor) for x in samples)).tobytes())


def drum_sounds(folder):
    rand = random.Random(1)

    def noise():
        return rand.uniform(-1, 1)

    def times(seconds):
        return [i / RATE for i in range(int(seconds * RATE))]

    kick = []
    phase = 0
    for t in times(0.45):
        phase += (48 + 150 * math.exp(-t * 38)) / RATE
        kick.append(math.sin(math.tau * phase) * math.exp(-t * 9))
    save_sound(folder + "/Kick.wav", kick)

    snare = []
    for i in range(int(0.35 * RATE)):
        tone = math.sin(math.tau * 190 * i / RATE) * math.exp(-i / RATE * 28) * 0.7
        snare.append(tone + noise() * math.exp(-i / RATE * 17))
    save_sound(folder + "/Snare.wav", snare)

    hiss = [noise() for _ in times(0.12)]
    hihat = [(hiss[i] - hiss[i - 1]) * math.exp(-i / RATE * 60) for i in range(1, len(hiss))]
    save_sound(folder + "/Hi-Hat.wav", hihat)

    hiss = [noise() for _ in times(0.14)]
    shaker = [
        (hiss[i] - hiss[i - 1]) * math.exp(-i / RATE * 34) * min(1, i / RATE * 60)
        for i in range(1, len(hiss))
    ]
    save_sound(folder + "/Shaker.wav", shaker)


def frequency(pitch):
    return 440 * 2 ** ((pitch - 69) / 12)


def take(path, bars, seed, busy, pitches, rough=0.12, gap=0.34):
    """something that sounds and looks like a sung or played take: phrases of syllables with an
    attack, a body and breath between them. busy: most syllables in a phrase. rough: how much noise.
    gap: seconds between two phrases"""
    rand = random.Random(seed)
    frequencies = [frequency(pitch) for pitch in pitches]
    end = bars * BAR
    samples = [0.0] * int(end * RATE)
    now = 0.12
    while now < end - 0.6:
        for _ in range(rand.randint(3, busy)):
            length = rand.uniform(0.16, 0.62)
            loudness = rand.uniform(0.35, 1.0)
            add_syllable(samples, now, length, loudness, rand.choice(frequencies), rough, rand)
            now += length * rand.uniform(0.82, 1.04)
            if now > end - 0.7:
                break
        now += rand.uniform(gap * 0.6, gap * 1.8)
    save_sound(path, samples)


def add_syllable(samples, start, length, loudness, pitch, rough, rand):
    """pitch: in Hz"""
    first = int(start * RATE)
    count = int(length * RATE)
    attack = rand.uniform(0.03, 0.09)  # part of the length
    phase = 0
    for i in range(min(count, len(samples) - first)):
        place = i / count
        swell = 1 - 0.25 * math.sin(place * 9 + pitch)
        envelope = min(1, place / attack) * (1 - place) ** 0.55 * swell
        vibrato = 1 + 0.012 * math.sin(i / RATE * 36)
        phase += pitch * vibrato / RATE
        x = math.tau * phase
        tone = (
            math.sin(x)
            + 0.55 * math.sin(2 * x + 0.4)
            + 0.4 * math.sin(3 * x)
            + 0.22 * math.sin(5 * x)
            + rough * rand.uniform(-1, 1)
        )
        samples[first + i] += loudness * envelope * tone


def sounds_of_song(folder):
    drum_sounds(folder)
    take(folder + "/vocal1.wav", 8, 3, 7, (60, 63, 65, 67, 68), gap=0.45)
    take(folder + "/vocal2.wav", 8, 11, 9, (65, 67, 68, 72, 75), gap=0.3)
    take(folder + "/vocal3.wav", 4, 5, 5, (60, 63, 67), gap=0.7)
    take(folder + "/back.wav", 8, 21, 6, (60, 63, 65, 68), gap=0.8)
    take(folder + "/guitar1.wav", 8, 31, 12, (41, 48, 51, 53, 56), rough=0.3, gap=0.08)
    take(folder + "/guitar2.wav", 8, 32, 12, (41, 48, 53, 56, 60), rough=0.3, gap=0.08)


# ---------------- REAPER with the song ----------------


class Studio:
    """REAPER with the song. theme: dark13, classic or None for REAPER as it comes. song: a folder
    with song.rpp and audio/ in place of the song that is made here. prepare: is called with the lab
    before REAPER starts. size: of the screen. options: more of them for install.py"""

    def __init__(
        self,
        theme="dark13",
        song=None,
        dock=DOCK,
        offset=0,
        prepare=None,
        size=(WIDTH, HEIGHT),
        options=(),
    ):
        ini = {
            "dockheight": dock * SCALE,
            "diskcheck": 0,
            "undomaxmem": 100,
            "mixwnd_vis": 1,
            "mixwnd_dock": 1,
        }
        screen = {"size": size, "scale": float(SCALE)}
        if theme:
            self.lab = installed(offset, variant=theme, more=options, ini=ini, **screen)
        else:
            self.lab = lab(offset, ini={**ini, "dockheight": 640}, **screen)
        self._give_synths()
        if song:
            shutil.copytree(song + "/audio", self.lab.dir + "/audio")
        else:
            sounds_of_song(self.lab.dir + "/audio")
        if prepare:
            prepare(self.lab)
        self.lab.start()
        self.lab.close_about()
        self.user = Keys(self.lab.d, self.lab)
        if song:
            print(self.lua(f'r.Main_openProject("noprompt:{song}/song.rpp")'), flush=True)
        else:
            with open(HERE + "/song.lua") as f:
                print(self.lab.lua(f.read(), timeout=90), flush=True)

    def _give_synths(self):
        """the plug-ins of the user that the song needs, and no others"""
        folder = self.lab.dir + "/home/.vst3"
        os.makedirs(folder)
        for name in SYNTHS:
            plugin = os.path.expanduser(f"~/.vst3/{name}.vst3")
            if os.path.isdir(plugin):
                os.symlink(plugin, f"{folder}/{name}.vst3")
        path = self.lab.dir + "/reaper.ini"
        with open(path) as f:
            settings = f.read()
        with open(path, "w") as f:
            f.write(re.sub(r"(?m)^vstpath64=.*", f"vstpath64={folder}", settings))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.lab.stop()

    def lua(self, code, timeout=60):
        """r: the functions of REAPER"""
        return self.lab.lua("local r=reaper " + code, timeout=timeout)

    def run(self, command):
        """command: a number or a name"""
        number = f'r.NamedCommandLookup("{command}")' if isinstance(command, str) else command
        self.lua(f"r.Main_OnCommand({number},0)")
        time.sleep(1.2)

    def open_panel(self, name):
        command = "_RSREAPERTINO_" + name
        state = self.lua(f'return r.GetToggleCommandState(r.NamedCommandLookup("{command}"))')
        if state[:1] != "1":
            self.run(command)

    def show_bars(self, first=1, last=37):
        start, end = (first - 1) * BAR, (last - 1) * BAR
        self.lua(f"r.GetSet_ArrangeView2(0,true,0,0,{start},{end}) r.UpdateArrange()")
        time.sleep(0.5)

    def cursor(self, bar):
        self.lua(f"r.SetEditCurPos({(bar - 1) * BAR},false,false)")

    def select(self, track, region):
        """track: its name. region: its number on this track, from 0"""
        self.lua(
            f"""
            local track
            for i = 0, r.CountTracks(0) - 1 do
              local _, name = r.GetTrackName(r.GetTrack(0, i))
              if name == "{track}" then track = r.GetTrack(0, i) end
            end
            r.SetOnlyTrackSelected(track)
            r.SelectAllMediaItems(0, false)
            r.SetMediaItemSelected(r.GetTrackMediaItem(track, {region}), true)
            r.UpdateArrange()
            """
        )
        time.sleep(0.6)

    def hide_mouse(self):
        self.user.move(1900 * SCALE, 1078 * SCALE)

    def play(self, bar):
        self.lua(f"r.SetEditCurPos({(bar - 1) * BAR},false,true) r.OnPlayButton()")

    def stop(self):
        self.lua("r.OnStopButton()")

    def shot(self, path):
        self.hide_mouse()
        time.sleep(0.4)
        self.lab.shot(path, WITHOUT_MENU_BAR)
        print(path, flush=True)

    def shot_playing(self, path, bar, seconds=2.2):
        """a picture while the song plays, so the meters show something"""
        self.hide_mouse()
        self.play(bar)
        time.sleep(seconds)
        self.lab.shot(path, WITHOUT_MENU_BAR)
        self.stop()

    def film(self, path, bar, bars):
        """so many bars while the cycle goes round, so the film starts again without a jump"""
        start, end = (bar - 1) * BAR, (bar - 1 + bars) * BAR
        self.lua(
            'r.SNM_SetIntConfigVar("vuupdfreq",60) '
            f"r.GetSet_LoopTimeRange(true,true,{start},{end},false)"
        )
        self.hide_mouse()
        self.play(bar)
        time.sleep(bars * BAR - 1)
        command = ["ffmpeg", "-y", "-loglevel", "error"]
        command += ["-f", "x11grab", "-framerate", "60", "-draw_mouse", "0"]
        command += ["-video_size", f"{WIDTH}x{HEIGHT - MENU_BAR}"]
        command += ["-i", f"{self.lab.d}+0,{MENU_BAR}"]
        command += ["-t", f"{bars * BAR:.3f}"]
        command += ["-c:v", "libx264", "-preset", "ultrafast", "-qp", "8", "-pix_fmt", "yuv420p"]
        subprocess.run([*command, path], env=self.lab.env, check=True)
        self.stop()


# ---------------- The pictures ----------------
# Each function gets the path of its files without the ending


def hero(path):
    """tracks and mixer, still and film. The film is four bars long and starts again without a
    jump"""
    with Studio("dark13", dock=LOW_DOCK) as studio:
        studio.show_bars()
        time.sleep(1)
        studio.shot_playing(path + ".png", 19)
        studio.film(path + ".mkv", 17, 4)


def mixer(path):
    """the mixer so high that it shows the lists of plug-ins and sends, with MIDI FX, instrument and
    Audio FX in their places. song.lua adds the plug-ins without ReaPertino, so they are sorted here"""
    with Studio("dark13") as studio:
        studio.show_bars()
        # without a selected track the command sorts all of them
        studio.lua(
            f"selected = r.GetSelectedTrack(0, 0) r.Main_OnCommand({UNSELECT_ALL_TRACKS}, 0)"
        )
        studio.run("_RSREAPERTINO_PLUGINS_SORT")
        studio.lua("r.SetOnlyTrackSelected(selected)")
        time.sleep(1)
        studio.shot_playing(path + ".png", 19)


def classic(path):
    with Studio("classic", dock=LOW_DOCK) as studio:
        studio.show_bars()
        time.sleep(1)
        studio.shot_playing(path + ".png", 19)


def stock(path):
    """the same song in REAPER as it comes"""
    with Studio(None) as studio:
        studio.show_bars()
        time.sleep(1)
        studio.shot_playing(path + ".png", 19)


# (pitch, name, the steps that sound)
BEAT = [
    (36, "Kick", (1, 5, 9, 13, 16)),
    (38, "Snare", (5, 13)),
    (39, "Clap", (5, 13, 15)),
    (42, "Hi-Hat", (1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15)),
    (46, "Open%20Hat", (4, 8, 12, 16)),
    (70, "Shaker", range(1, 17)),
    (56, "Cowbell", (3, 6, 11, 14)),
]


def pattern_text():
    """BEAT as scripts/reapertino_pattern.lua reads it"""
    rows = [
        f"id={i};kind=note;num={pitch};name={name}:" + ",".join(f"{step}x" for step in steps)
        for i, (pitch, name, steps) in enumerate(BEAT, 1)
    ]
    head = "1|len=16;rate=240;mode=fwd;swing=54;div=240;ch=10;seed=5;ids=20"
    return "|".join([head, *rows])


def steps(path):
    with Studio("dark13") as studio:
        studio.show_bars(15, 31)
        studio.lua(
            f"""
            PE = dofile("{ROOT}/scripts/reapertino_pattern.lua")
            local track = r.GetTrack(0, 0)
            local item = r.CreateNewMIDIItemInProj(track, {16 * BAR}, {24 * BAR}, false)
            local take = r.GetActiveTake(item)
            r.GetSetMediaItemTakeInfo_String(take, "P_NAME", "Main Beat", true)
            r.SetMediaItemInfo_Value(item, "B_LOOPSRC", 1)
            PE.write(take, PE.decode([==[{pattern_text()}]==]))
            """
        )
        studio.select("Drums", 0)
        studio.open_panel("STEPS")
        time.sleep(1.5)
        studio.cursor(17)
        studio.shot_playing(path + ".png", 17, 1.6)
        studio.film(path + ".mkv", 17, 2)


# (label of the control, value, which one of those with this label)
KNOBS = [
    ("Shape", 0.62, 1),
    ("Voices", 0.3, 1),
    ("Unison Detune", 0.4, 1),
    ("Cutoff", 0.42, 1),
    ("Resonance", 0.35, 1),
    ("Env Amount", 0.72, 1),
    ("Attack", 0.12, 1),
    ("Sustain", 0.45, 1),
    ("Decay", 0.5, 1),
    ("Release", 0.35, 1),
    ("Decay", 0.55, 2),
    ("Sustain", 0.6, 2),
    ("Portamento", 0.2, 1),
]


def smart(path):
    knobs = ", ".join(f'{{ "{label}", {value}, {which} }}' for label, value, which in KNOBS)
    with Studio("dark13") as studio:
        studio.show_bars(1, 33)
        studio.select("Sub Bass", 1)
        studio.open_panel("SMART")
        time.sleep(1.5)
        studio.lua(
            f"""
            local E = dofile("{ROOT}/scripts/reapertino_smart_engine.lua")
            local track = r.GetSelectedTrack(0, 0)
            local function control(label, which)
              for _, block in ipairs(E.layout(track).blocks) do
                for _, group in ipairs(block.groups) do
                  for _, c in ipairs(group) do
                    if c.label == label then
                      which = which - 1
                      if which == 0 then return c end
                    end
                  end
                end
              end
            end
            -- ReaSynth in the place of the synth has no such control
            local filter_type = control("Type", 1)
            if filter_type then E.pick(track, filter_type, .066) end
            for _, knob in ipairs({{ {knobs} }}) do
              local c = control(knob[1], knob[3])
              if c then E.jump(track, c, knob[2]) end
            end
            """
        )
        time.sleep(1.5)
        studio.shot_playing(path + ".png", 17, 1.2)


# in the header of the Smart Controls, before SCALE
BUTTON_EQ = (1115, 702)
BUTTON_ANALYZER = (1805, 702)
# parameters of ReaEQ from 0 to 1: frequency, gain and width of its first four bands
CURVE = {0: 0.24, 1: 0.10, 3: 0.44, 4: 0.17, 6: 0.62, 7: 0.33, 9: 0.80, 10: 0.36}


def equalizer(path):
    with Studio("dark13") as studio:
        studio.show_bars(1, 33)
        studio.select("Lead Vocal", 1)
        studio.open_panel("SMART")
        time.sleep(1.5)
        for x, y in (BUTTON_EQ, BUTTON_ANALYZER):
            studio.user.click(x * SCALE, y * SCALE)
            time.sleep(1)
        values = ", ".join(f"[{number}] = {value}" for number, value in CURVE.items())
        studio.lua(
            f"""
            local track = r.GetSelectedTrack(0, 0)
            local equalizer = r.TrackFX_AddByName(track, "ReaEQ", false, 0)
            for number, value in pairs({{ {values} }}) do
              r.TrackFX_SetParam(track, equalizer, number, value)
            end
            """
        )
        studio.shot_playing(path + ".png", 17, 2.2)


def piano(path):
    with Studio("dark13") as studio:
        studio.show_bars(9, 31)
        studio.select("Synth Lead", 1)
        studio.cursor(17)
        studio.user.press("p")
        time.sleep(2.5)
        studio.lua(
            "for i=1,5 do "
            f"r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),{MIDI_ZOOM_IN_VERTICALLY}) end"
        )
        time.sleep(0.8)
        studio.shot_playing(path + ".png", 18, 0.8)


def library(path):
    def give_presets(r):
        folder = r.dir + "/home/.local/share"
        os.makedirs(folder)
        os.symlink(os.path.expanduser("~/.local/share/surge-xt"), folder + "/surge-xt")

    with Studio("dark13", dock=LOW_DOCK, prepare=give_presets) as studio:
        studio.show_bars(1, 31)
        studio.select("Synth Lead", 1)
        studio.open_panel("LIBRARY")
        time.sleep(8)
        studio.shot(path + ".png")


LOOPS = {
    "Drums": [
        "Midnight Groove 118bpm",
        "Dusty Break 92bpm",
        "Tape Kit 104bpm",
        "Neon Shuffle 122bpm",
        "Brushes 88bpm",
        "Warehouse 126bpm",
    ],
    "Bass": ["Rubber Bass 118bpm Fm", "Low Tide 92bpm Am", "Analog Pulse 120bpm Cm"],
    "Synth": [
        "Glass Arp 118bpm Fm",
        "Slow Bloom 90bpm Ab",
        "Night Bus 110bpm Dm",
        "Polar Pad 118bpm Db",
    ],
    "Guitar": ["Palm Mute 118bpm Fm", "Clean Chorus 100bpm C"],
    "Vocals": ["Ooh Stack 118bpm Ab", "Breathy Hook 104bpm Fm"],
    "Piano": ["Felt Chords 82bpm Eb", "House Piano 122bpm Cm"],
    "Strings": ["Slow Swell 76bpm Fm"],
}


def make_loops(r):
    """sound files with the names in LOOPS, four bars each with random notes"""
    paths = [f"{folder}/{name}" for folder, names in LOOPS.items() for name in names]
    for seed, name in enumerate(paths, 1):
        rand = random.Random(seed)
        tempo = int(re.search(r"(\d+)bpm", name)[1])
        samples = [0.0] * round(16 * 60 / tempo * RATE)
        for step in range(32):
            if rand.random() < 0.72 or step % 8 == 0:
                first = round(step / 32 * len(samples))
                pitch = rand.choice((55, 110, 165, 220))
                length = int(RATE * rand.uniform(0.08, 0.3))
                for i in range(min(length, len(samples) - first)):
                    tone = math.sin(math.tau * pitch * i / RATE) * math.exp(-i / length * 4)
                    samples[first + i] += tone * rand.uniform(0.7, 1)
        save_sound(f"{r.dir}/home/Loops/{name}.wav", samples)


def loops(path):
    with Studio("dark13", dock=LOW_DOCK, prepare=make_loops) as studio:
        studio.show_bars(1, 31)
        studio.select("Electric Guitar", 1)
        studio.open_panel("LOOPS")
        time.sleep(6)
        studio.shot(path + ".png")


# track, its colour, and in which scene which loop of LOOPS stands
LIVE_TRACKS = (
    ("Drums", 0xE8941E, {1: 0, 2: 1, 3: 2, 4: 0, 6: 1}),
    ("Percussion", 0xC8B428, {2: 3, 3: 4, 4: 3}),
    ("Bass", 0x3FA64E, {1: 6, 2: 7, 3: 8, 5: 6}),
    ("Synth", 0x2F78D4, {2: 9, 3: 10, 5: 11, 6: 12}),
    ("Vocals", 0x8A55D0, {3: 15, 4: 16, 5: 15}),
)


def live(path):
    """Live Loops while the second scene plays and the third waits"""
    names = [f"{folder}/{name}" for folder, loops in LOOPS.items() for name in loops]
    with Studio("dark13", dock=LOW_DOCK, prepare=make_loops) as studio:
        studio.lua(
            "r.Main_OnCommand(40296,0) r.Main_OnCommand(40005,0) r.SetCurrentBPM(0,110,false)"
        )
        for i, (name, color, cells) in enumerate(LIVE_TRACKS):
            puts = "".join(
                f'E.put(t,{scene},(E.grid.from_file("{studio.lab.dir}/home/Loops/{names[n]}.wav"))) '
                for scene, n in cells.items()
            )
            red, green, blue = color >> 16, color >> 8 & 255, color & 255
            studio.lua(
                f"""local E=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_live_engine.lua")
                r.InsertTrackAtIndex({i},true) local t=r.GetTrack(0,{i}) r.GetSetMediaTrackInfo_String(t,"P_NAME","{name}",true)
                r.SetTrackColor(t,r.ColorToNative({red},{green},{blue})|0x1000000)
                r.SetMediaTrackInfo_Value(t,"D_VOL",0.3) {puts}"""
            )
        studio.open_panel("LIVE_LOOPS")
        time.sleep(6)
        place = studio.lua('return r.GetExtState("ReaPertinoLive","window")').split()
        left, _, right, bottom = map(int, place)
        head = 150 * SCALE
        cell = (right - left - head) // 8

        def scene(number):
            studio.user.click(left + head + (number - 0.5) * cell, bottom - 15 * SCALE)
            studio.hide_mouse()

        scene(2)
        time.sleep(4.5)
        scene(3)
        time.sleep(0.3)
        studio.lab.shot(path + ".png", WITHOUT_MENU_BAR)
        studio.stop()


def lists(path):
    with Studio("dark13", dock=LOW_DOCK) as studio:
        studio.show_bars(1, 31)
        studio.select("Synth Lead", 1)
        studio.open_panel("LISTS")
        time.sleep(2)
        studio.cursor(17)
        studio.shot(path + ".png")


# ---------------- Flex: drums over four microphones ----------------

# name: colour of the track, how loud it hears kick, snare and hi-hat, seconds until the sound is
# there
MICROPHONES = {
    "Kick In": ((214, 92, 74), (1, 0.05, 0.02), 0),
    "Snare Top": ((222, 164, 62), (0.07, 1, 0.09), 0),
    "Overheads": ((86, 140, 206), (0.22, 0.6, 0.8), 0.003),
    "Room": ((110, 170, 104), (0.5, 0.55, 0.28), 0.009),
}
DRUMS = ("Kick", "Snare", "Hi-Hat")
# (seconds, loudness) of what comes back from the walls of the room
ECHOES = ((0, 1), (0.031, 0.34), (0.057, 0.22), (0.093, 0.13))


def drum_hits():
    """[(16th note, drum, loudness)] of four bars"""
    hits = []
    for bar in range(4):
        second = bar % 2
        kick = [(0, 1), (7, 0.8), (10, 0.95)]
        snare = [(4, 1), (12, 1)]
        if second:
            kick += [(13, 0.7)]
            snare += [(9, 0.22), (15, 0.3)]
        else:
            snare += [(6, 0.2)]
        hihat = [(step, 0.5 if step % 4 else 0.8) for step in range(0, 16, 2)]
        for drum, its_hits in zip(DRUMS, (kick, snare, hihat)):
            hits += [(bar * 16 + step, drum, loudness) for step, loudness in its_hits]
    return hits


def drum_sound(path):
    """samples from -1 to 1. It fades out: the end of a sound cut off would be a hit of its own"""
    with wave.open(path) as f:
        samples = array.array("h", f.readframes(f.getnframes()))
    count = len(samples)
    return [x / 32768 * min(1, (count - i) / count * 3) for i, x in enumerate(samples)]


def make_drum_takes(r):
    """four bars of drums over four microphones, played by a human"""
    folder = r.dir + "/audio"
    sounds = {drum: drum_sound(f"{folder}/{drum}.wav") for drum in DRUMS}
    rand = random.Random(9)
    late = [rand.gauss(3, 9.5) / 1000 for _ in range(64)]  # seconds, for each 16th note
    for name, (_, hears, delay) in MICROPHONES.items():
        samples = [0.0] * int(4 * BAR * RATE)
        for step, drum, loudness in drum_hits():
            level = hears[DRUMS.index(drum)] * loudness
            start = int((step * BAR / 16 + max(-step, late[step]) + delay) * RATE)
            for wait, strength in ECHOES if name == "Room" else ECHOES[:1]:
                first = start + int(wait * RATE)
                for i, x in enumerate(sounds[drum]):
                    if first + i < len(samples):
                        samples[first + i] += x * level * strength
        save_sound(f"{folder}/{name}.wav", samples)


def add_microphones(studio):
    """one track for each, above the others, with a region of four bars from bar 17 on"""
    for i, (name, (colour, _, _)) in enumerate(MICROPHONES.items()):
        studio.lua(
            f"""
            r.InsertTrackAtIndex({i}, true)
            local track = r.GetTrack(0, {i})
            r.GetSetMediaTrackInfo_String(track, "P_NAME", "{name}", true)
            r.SetTrackColor(track, r.ColorToNative({colour[0]}, {colour[1]}, {colour[2]}))
            local item = r.AddMediaItemToTrack(track)
            local take = r.AddTakeToMediaItem(item)
            local file = [[{studio.lab.dir}/audio/{name}.wav]]
            r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile(file))
            r.GetSetMediaItemTakeInfo_String(take, "P_NAME", "{name}", true)
            r.SetMediaItemInfo_Value(item, "D_POSITION", {16 * BAR})
            r.SetMediaItemInfo_Value(item, "D_LENGTH", {4 * BAR})
            """
        )
    studio.show_bars(16, 22)
    studio.run(BUILD_MISSING_PEAKS)


def flex(path):
    """as they were played, and moved to the grid"""
    with Studio("dark13", prepare=make_drum_takes) as studio:
        add_microphones(studio)
        studio.lua(
            """
            r.SelectAllMediaItems(0, false)
            for i = 0, 3 do
              r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0, i), 0), true)
            end
            r.SetOnlyTrackSelected(r.GetTrack(0, 0))
            r.UpdateArrange()
            """
        )
        studio.cursor(17)
        studio.open_panel("FLEX")
        time.sleep(5)
        studio.shot(path + "-played.png")
        # the button Quantize of the panel
        studio.user.click(666 * SCALE, (1080 - DOCK + 20) * SCALE)
        time.sleep(1.5)
        studio.shot(path + ".png")


# ---------------- Flex Pitch: somebody sings ----------------

# four bars in F minor: (16th note where it begins, how many, MIDI note, cents beside it)
MELODY = (
    (0, 3, 65, -24),
    (3, 1, 67, 18),
    (4, 4, 68, 31),
    (8, 2, 67, -12),
    (10, 2, 65, 22),
    (12, 4, 63, -38),
    (18, 2, 60, 15),
    (20, 2, 63, -20),
    (22, 2, 65, 27),
    (24, 6, 68, -29),
    (30, 2, 70, 34),
    (32, 6, 72, -22),
    (38, 2, 70, 16),
    (40, 4, 68, -33),
    (44, 2, 67, 25),
    (46, 2, 65, -10),
    (50, 2, 63, 30),
    (52, 2, 65, -26),
    (54, 2, 67, 19),
    (56, 7, 65, -31),
)
SUNG_LATE = 0.03  # seconds: all of it
BREATH = 0.09  # seconds of silence before a rest
# what makes a vowel of it: (Hz, how wide, how strong)
FORMANTS = ((700, 210, 0.8), (1250, 260, 0.45), (2700, 380, 0.2))


def vowel(phase, hz):
    """one sample of the voice"""
    sample = 0
    for k in range(1, 12):
        level = 0.5 / k
        for middle, width, strength in FORMANTS:
            level += math.exp(-(((k * hz - middle) / width) ** 2)) * strength
        sample += math.sin(math.tau * phase * k) * level
    return sample


def make_song_line(path):
    """MELODY as somebody sings it: the voice comes from below, wanders, and long notes get a vibrato"""
    rand = random.Random(5)
    step = BAR / 16
    begins = {note[0] for note in MELODY}
    samples = [0.0] * int(4 * BAR * RATE)
    phase, pitch = 0, None
    for start, count, midi_note, cents in MELODY:
        goes_on = start + count in begins  # the next note follows without a breath
        begin = start * step + SUNG_LATE
        end = (start + count) * step + SUNG_LATE - (0 if goes_on else BREATH)
        from_pitch = pitch  # None after a breath
        wander = rand.uniform(-0.12, 0.12)
        for i in range(math.ceil(begin * RATE), min(len(samples), math.ceil(end * RATE))):
            t = i / RATE - begin
            goal = midi_note + cents / 100 + wander * math.sin(t * 2.1)
            vibrato = 0.32 * min(1, max(0, (t - 0.25) / 0.35)) * math.sin(math.tau * 5.4 * t)
            pitch = goal + vibrato
            if from_pitch is None:
                pitch -= 1.1 * math.exp(-t * 24)
            else:
                pitch += (from_pitch - goal) * math.exp(-t * 30)
            hz = frequency(pitch)
            phase += hz / RATE
            loudness = 0.8 + 0.2 * math.sin(min(3.1, t * 4))
            if from_pitch is None:
                loudness *= min(1, t / 0.05)
            if not goes_on:
                loudness *= min(1, max(0, end - i / RATE) / 0.08)
            samples[i] = loudness * vowel(phase, hz)
        if not goes_on:
            pitch = None
    save_sound(path, samples)


def pitch(path):
    """as it was sung, and moved to the notes of F minor"""
    with Studio("dark13", prepare=lambda r: make_song_line(r.dir + "/audio/lead.wav")) as studio:
        studio.lua(
            f"""
            r.InsertTrackAtIndex(0, true)
            local track = r.GetTrack(0, 0)
            r.GetSetMediaTrackInfo_String(track, "P_NAME", "Vocal Chorus", true)
            r.SetTrackColor(track, r.ColorToNative(86, 140, 206))
            local item = r.AddMediaItemToTrack(track)
            local take = r.AddTakeToMediaItem(item)
            local file = [[{studio.lab.dir}/audio/lead.wav]]
            r.SetMediaItemTake_Source(take, r.PCM_Source_CreateFromFile(file))
            r.GetSetMediaItemTakeInfo_String(take, "P_NAME", "Vocal Chorus", true)
            r.SetMediaItemInfo_Value(item, "D_POSITION", {16 * BAR})
            r.SetMediaItemInfo_Value(item, "D_LENGTH", {4 * BAR})
            r.SetExtState("ReaPertino", "flex_mode", "pitch", true)
            """
        )
        studio.show_bars(16, 22)
        studio.run(BUILD_MISSING_PEAKS)
        studio.select("Vocal Chorus", 0)
        studio.cursor(17)
        studio.open_panel("FLEX")
        time.sleep(6)
        studio.shot(path + "-sung.png")
        # the button Quantize of the panel
        studio.user.click(664 * SCALE, (1080 - DOCK + 20) * SCALE)
        time.sleep(1.5)
        studio.shot(path + ".png")


# ---------------- The setup window ----------------

PREVIEW_WIDTH, PREVIEW_HEIGHT = 1260, 800
# ending of the file: width. For the scales of the setup window
PREVIEW_SIZES = {"@75": 435, "": 580, "@150": 870, "@200": 1160}
# what somebody can choose there: options for install.py
PREVIEW_PARTS = {
    "all": [],
    "panels": ["--no-keys", "--no-mouse", "--no-menus", "--no-prefs"],
    "look": ["--no-panels", "--no-prefs"],
}


def preview(path):
    """what the setup window shows (setup/<look>-<part>.png), in four sizes. path ends with the
    name, for example preview-dark13-look"""
    from PIL import Image

    folder, name = os.path.split(path)
    _, look, part = name.split("-")
    width, height = PREVIEW_WIDTH * SCALE, PREVIEW_HEIGHT * SCALE
    screen = (width, height + MENU_BAR)
    options = PREVIEW_PARTS[part]
    with Studio(look, dock=236, size=screen, options=options) as studio:
        studio.show_bars(1, 29)
        studio.select("Synth Lead", 1)
        if part != "look":
            studio.open_panel("INSPECTOR")
        time.sleep(1)
        studio.user.move(screen[0] - 3, screen[1] - 3)
        studio.cursor(9)
        time.sleep(0.6)
        file = f"{folder}/{look}-{part}"
        studio.lab.shot(file + ".png", f"{width}x{height}+0+{MENU_BAR}")
        with Image.open(file + ".png") as opened:
            image = opened.convert("RGB")
        for ending, new_width in PREVIEW_SIZES.items():
            size = new_width, round(new_width * PREVIEW_HEIGHT / PREVIEW_WIDTH)
            small = image.resize(size, Image.LANCZOS)
            small = small.quantize(256, kmeans=3, dither=Image.Dither.NONE)
            small.save(f"{file}{ending}.png", optimize=True)


# ---------------- All of them ----------------


def newtracks(path):
    with Studio("dark13", dock=LOW_DOCK) as studio:
        studio.show_bars()
        studio.open_panel("NEW_TRACKS")
        time.sleep(2)
        studio.shot(path + ".png")


def bounce(path):
    with Studio("dark13", dock=LOW_DOCK) as studio:
        studio.show_bars()
        studio.select("Synth Lead", 1)
        studio.open_panel("BOUNCE_REGIONS")
        time.sleep(2)
        studio.user.move(5, 5)
        time.sleep(0.5)
        studio.lab.shot(path + ".png", WITHOUT_MENU_BAR)


def with_drums(path, panel):
    """a window of ours over the drum tracks, the first one is selected"""
    with Studio("dark13", dock=LOW_DOCK, prepare=make_drum_takes) as studio:
        add_microphones(studio)
        studio.lua(
            """
            r.SelectAllMediaItems(0, false)
            r.SetOnlyTrackSelected(r.GetTrack(0, 0))
            r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0, 0), 0), true)
            r.UpdateArrange()
            """
        )
        studio.cursor(17)
        studio.open_panel(panel)
        time.sleep(4)
        studio.user.move(5, 5)
        time.sleep(0.5)
        studio.lab.shot(path + ".png", WITHOUT_MENU_BAR)


def drums(path):
    with_drums(path, "DRUM_REPLACE")


def sampler(path):
    with_drums(path, "SAMPLER_TRACK")


def transform(path):
    with Studio("dark13", dock=LOW_DOCK) as studio:
        studio.show_bars()
        studio.select("Synth Lead", 1)
        # the preset that was there last
        studio.lua('r.SetExtState("ReaPertinoLive", "TransformSet", "-\\tcrescendo\\t\\t", false)')
        studio.open_panel("TRANSFORM")
        time.sleep(2)
        studio.user.move(5, 5)
        time.sleep(0.5)
        studio.lab.shot(path + ".png", WITHOUT_MENU_BAR)


def alternatives(path):
    with Studio("dark13", dock=LOW_DOCK) as studio:
        studio.show_bars()
        studio.select("Synth Lead", 1)
        studio.run("_RSREAPERTINO_ALTERNATIVE_DUPLICATE")
        # another melody: every second region goes, the notes of the others are higher
        studio.lua("""
            local track = r.GetSelectedTrack(0, 0)
            local number = 0
            for i = r.CountTrackMediaItems(track) - 1, 0, -1 do
              local item = r.GetTrackMediaItem(track, i)
              if r.GetMediaItemInfo_Value(item, "C_LANEPLAYS") > 0 then
                number = number + 1
                local take = r.GetActiveTake(item)
                local _, notes = r.MIDI_CountEvts(take)
                for k = 0, notes - 1 do
                  local _, _, _, _, _, _, pitch = r.MIDI_GetNote(take, k)
                  r.MIDI_SetNote(take, k, nil, nil, nil, nil, nil, pitch + k % 3 * 2, nil, true)
                end
                r.MIDI_Sort(take)
                if number % 2 == 0 then r.DeleteTrackMediaItem(track, item) end
              end
            end
            """)
        studio.run("_RSREAPERTINO_ALTERNATIVE_NEW")
        studio.run("_RSREAPERTINO_ALTERNATIVE_PREV")
        studio.run("_RSREAPERTINO_ALTERNATIVE_SHOW")
        time.sleep(3)
        studio.shot(path + ".png")


PICTURES = {
    "hero": hero,
    "mixer": mixer,
    "classic": classic,
    "stock": stock,
    "steps": steps,
    "smart": smart,
    "equalizer": equalizer,
    "piano": piano,
    "library": library,
    "loops": loops,
    "live-loops": live,
    "lists": lists,
    "newtracks": newtracks,
    "bounce": bounce,
    "drum-replacement": drums,
    "sampler-track": sampler,
    "transform": transform,
    "alternatives": alternatives,
    "flex": flex,
    "pitch": pitch,
}
# only made when its name is given
EXTRA = {}
for look in ("dark13", "classic"):
    for part in PREVIEW_PARTS:
        EXTRA[f"preview-{look}-{part}"] = preview


def main():
    out = os.path.abspath(sys.argv[1])
    os.makedirs(out, exist_ok=True)
    for name in sys.argv[2:] or PICTURES:
        (PICTURES | EXTRA)[name](f"{out}/{name}")


if __name__ == "__main__":
    main()
