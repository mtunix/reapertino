-- The prepared layouts of the Smart Controls: the knobs that matter most of each plug-in, in groups.
-- Read by reapertino_smart_engine_prepared.lua.
--
-- ---------------- Adding a layout for another plug-in ----------------
--
-- 1. Put the plug-in on a track, first in its FX chain, select the track and run this as a new
--    script in REAPER. It lists all parameters: ident, name, value now.
--
--      local track = reaper.GetSelectedTrack(0, 0)
--      for param = 0, reaper.TrackFX_GetNumParams(track, 0) - 1 do
--        local _, ident = reaper.TrackFX_GetParamIdent(track, 0, param)
--        local _, name = reaper.TrackFX_GetParamName(track, 0, param)
--        local value = reaper.TrackFX_GetParamNormalized(track, 0, param)
--        reaper.ShowConsoleMsg(ident .. "   " .. name .. "   " .. value .. "\n")
--      end
--
-- 2. Add a layout to the list below:
--
--      {
--        name = "My Synth",
--        keys = "mysynth",
--        groups = {
--          {
--            "Filter",
--            { "Cutoff", "1945359057", "Filter 1 Cutoff", 0.48 },
--            { "Type", "1537728286", "Filter 1 Type", 0, kind = "menu" },
--          },
--        },
--      },
--
--    keys is the name of the plug-in in small letters without spaces and signs, without its format and
--    maker: "VST3i: TAL U-No-LX-V2 (TAL-Togu Audio Line)" is "talunolxv2". A plug-in with several
--    names has several keys with a space between them.
--    A group begins with its title, then come its controls.
--
-- 3. Run install.py, then close the Smart Controls and open them again.
--
-- 4. For a layout that shall come with ReaPertino: add the file of the plug-in to the list VST3 at the
--    top of tests/test_smart.py. Then python3 tests/test_smart.py plugins "My Synth" turns every
--    control of the layout in the real plug-in.
--
-- ---------------- A control ----------------
--
--   { label, ident, name of the parameter, its normal value, ... }
--
-- label         stands above the knob
-- ident         what the plug-in itself calls the parameter, without the number and the colon in
--               front ("319:1945359057" is "1945359057"). It stays the same when a new version adds
--               other parameters
-- name          for the same plug-in in another format, where the ident is a different one
-- normal value  from 0 to 1, as the plug-in starts. Alt-click goes there
--
-- And if it needs them:
--
-- nth = 2          the second parameter with this name
-- kind = "menu"    or "switch". Without it: a knob
-- curve = 2        or 3: a finer hold of the low values
-- live = "M1:"     the plug-in names the parameter itself (macros, effects). The label is that name
--                  without these words in front, and the control is left out while there is nothing
--                  behind it
-- more = { { ident, name, value }, ... }
--                  switches that the knob turns on when they are off, because it is not heard
--                  without them
-- needs = { { reason, { ident, ">", value }, ... }, ... }
--                  the control is not heard as long as the condition is not true: another parameter
--                  above (">") a value, below ("<") it or not equal ("~") to it. Then the control is
--                  dim and says the reason. Of several conditions behind one reason one is enough;
--                  with several reasons all must be true. The helpers above() and below() write the
--                  usual case
-- wake = "a_filter1_type"
--                  only for Surge XT: choosing a type wakes this filter. The condition { "awake" }
--                  is true when no filter is asleep
--
-- The values were taken from the parameter lists of the installed plug-ins (December 2026).

-- ---------------- Reasons why a control is not heard ----------------

local function above(ident, value, reason)
  return { reason, { ident, ">", value } }
end
local function below(ident, value, reason)
  return { reason, { ident, "<", value } }
end
local SUSTAIN_IS_FULL = "Sustain is full, so there is nothing to fall to"

-- Surge XT
local FILTER_IS_OFF = "the filter is off. Choose a filter type first"
local SURGE_FILTER_ON = above("1537728286", 0.006, FILTER_IS_OFF)
local SURGE_FILTER_AWAKE = { FILTER_IS_OFF, { "awake" } }
local SURGE_FILTER_ENVELOPE = { "Env Amount of the filter is 0", { "1996210649", "~", 0.5 } }

-- ---------------- The layouts ----------------

return {
  {
    name = "Surge XT",
    keys = "surgext",
    groups = {
      {
        "Macros",
        { "", "825615485", "M1: -", 0, live = "M1:" },
        { "", "825615486", "M2: -", 0, live = "M2:" },
        { "", "825615487", "M3: -", 0, live = "M3:" },
        { "", "825615488", "M4: -", 0, live = "M4:" },
      },
      {
        "Oscillator",
        { "", "627352114", "A Osc 1 Shape", 0.5, live = "A Osc 1" },
        { "Voices", "627352120", "A Osc 1 Unison Voices", 0.005 },
        {
          "",
          "627352119",
          "A Osc 1 Unison Detune",
          0.1,
          live = "A Osc 1",
          needs = { above("627352120", 0.03, "there is one voice only. Turn up Voices first") },
        },
      },
      {
        "Filter",
        { "Type", "1537728286", "A Filter 1 Type", 0.005, kind = "menu", wake = "a_filter1_type" },
        {
          "Cutoff",
          "1945359057",
          "A Filter 1 Cutoff",
          0.4846,
          needs = { SURGE_FILTER_ON, SURGE_FILTER_AWAKE },
        },
        {
          "Resonance",
          "8095466",
          "A Filter 1 Resonance",
          0,
          needs = { SURGE_FILTER_ON, SURGE_FILTER_AWAKE },
        },
        {
          "Env Amount",
          "1996210649",
          "A Filter 1 FEG Mod Amount",
          0.5,
          needs = { SURGE_FILTER_ON, SURGE_FILTER_AWAKE },
        },
      },
      {
        "Filter Envelope",
        {
          "Attack",
          "1601163268",
          "A Filter EG Attack",
          0,
          needs = { SURGE_FILTER_ON, SURGE_FILTER_AWAKE, SURGE_FILTER_ENVELOPE },
        },
        {
          "Decay",
          "538873470",
          "A Filter EG Decay",
          0.4615,
          needs = {
            SURGE_FILTER_ON,
            SURGE_FILTER_AWAKE,
            SURGE_FILTER_ENVELOPE,
            below("1214887911", 1, SUSTAIN_IS_FULL),
          },
        },
        {
          "Sustain",
          "1214887911",
          "A Filter EG Sustain",
          1,
          needs = { SURGE_FILTER_ON, SURGE_FILTER_AWAKE, SURGE_FILTER_ENVELOPE },
        },
      },
      {
        "Envelope",
        { "Attack", "2005836581", "A Amp EG Attack", 0 },
        {
          "Decay",
          "1798853437",
          "A Amp EG Decay",
          0.4615,
          needs = { below("874858726", 1, SUSTAIN_IS_FULL) },
        },
        { "Sustain", "874858726", "A Amp EG Sustain", 1 },
        { "Release", "1669861066", "A Amp EG Release", 0.2308 },
      },
      {
        "Output",
        { "High Pass", "1013001228", "A Highpass", 0 },
        { "Pan", "92522431", "A Pan", 0.5 },
        { "Portamento", "994712943", "A Portamento", 0 },
        { "Volume", "1298982072", "A Volume", 0.8909 },
      },
    },
  },
  {
    name = "Diva",
    keys = "diva",
    groups = {
      {
        "Oscillators",
        { "Model", "85", "Model", 0, kind = "menu", nth = 3 },
        { "Osc 1", "97", "Volume1", 0 },
        { "Osc 2", "98", "Volume2", 1 },
        { "Noise", "122", "NoiseVol", 0 },
      },
      {
        "Filter",
        { "Model", "147", "Model", 0, kind = "menu", nth = 5 },
        { "Cutoff", "148", "Frequency", 0.0917, nth = 2 },
        { "Resonance", "149", "Resonance", 0, nth = 2 },
        { "Env Amount", "151", "FreqModDepth", 0.5, nth = 2 },
      },
      {
        "Filter Envelope",
        { "Attack", "44", "Attack", 0, nth = 2 },
        { "Decay", "45", "Decay", 0.45, nth = 2 },
      },
      {
        "Envelope",
        { "Attack", "33", "Attack", 0.15 },
        { "Decay", "34", "Decay", 0.335 },
        { "Sustain", "35", "Sustain", 0.8 },
        {
          "Release",
          "36",
          "Release",
          0.35,
          needs = {
            above(
              "38",
              0.2,
              "the envelope model ADS has no release. Choose another one in the window of Diva"
            ),
          },
        },
      },
      {
        "Output",
        { "Effect 1", "1", "Active #FX1", 0, kind = "switch" },
        { "Effect 2", "2", "Active #FX2", 1, kind = "switch" },
        { "Glide", "8", "Glide", 0.08 },
        { "Volume", "0", "Output", 0.37 },
      },
    },
  },
  {
    name = "Hive",
    keys = "hive",
    groups = {
      {
        "Oscillators",
        { "Osc 1 Wave", "21", "Wave", 1, kind = "menu" },
        { "Osc 1", "23", "Volume", 1 },
        { "Sub 1", "28", "Sub Volume", 0.23 },
        {
          "Detune",
          "18",
          "Detune",
          0.05,
          needs = { above("22", 0.03, "there is one voice only (Unison 1)") },
        },
        { "Osc 2", "64", "Volume", 0, nth = 3 },
      },
      {
        "Filter",
        { "Type", "33", "Type", 0.1, kind = "menu" },
        { "Cutoff", "35", "Cutoff", 0.0583 },
        { "Resonance", "36", "Resonance", 0 },
        { "Env Amount", "38", "Env Depth", 0.5 },
      },
      {
        "Filter Envelope",
        { "Attack", "49", "Attack", 0, nth = 2 },
        { "Decay", "50", "Decay", 0.61, nth = 2 },
      },
      {
        "Envelope",
        { "Attack", "43", "Attack", 0.06 },
        { "Decay", "44", "Decay", 0.33 },
        { "Sustain", "45", "Sustain", 0.8 },
        { "Release", "46", "Release", 0.3 },
      },
      {
        "Output",
        { "Delay", "127", "DryWetMix", 0.5 },
        { "Reverb", "138", "Dry/Wet Mix", 0 },
        { "Glide", "11", "Glide", 0 },
        { "Volume", "0", "Output", 0.5 },
      },
    },
  },
  {
    name = "Dexed",
    keys = "dexed",
    groups = {
      {
        "Algorithm",
        { "Algorithm", "225490031", "Algorithm", 1 },
        { "Feedback", "1955982213", "Feedback", 1 },
      },
      {
        "Operators",
        { "OP 1", "256374419", "OP1 Output Level", 1 },
        { "OP 2", "385457138", "OP2 Output Level", 1 },
        { "OP 3", "514539857", "OP3 Output Level", 1 },
        { "OP 4", "643622576", "OP4 Output Level", 1 },
        { "OP 5", "772705295", "OP5 Output Level", 1 },
        { "OP 6", "901788014", "OP6 Output Level", 1 },
      },
      {
        "LFO",
        {
          "Rate",
          "91373749",
          "Lfo Rate",
          0.3535,
          needs = {
            {
              "Pitch and Volume of the LFO are 0",
              { "1925382865", ">", 0 },
              { "413850804", ">", 0 },
            },
          },
        },
        { "Pitch", "1925382865", "Lfo Pm Depth", 0 },
        {
          "Volume",
          "413850804",
          "Lfo Amp Depth",
          0,
          needs = {
            {
              "no operator listens to it: Amp Mod Sens is 0 for all",
              { "1816443214", ">", 0 },
              { "1945525933", ">", 0 },
              { "2074608652", ">", 0 },
              { "56207723", ">", 0 },
              { "185290442", ">", 0 },
              { "314373161", ">", 0 },
            },
          },
        },
        {
          "Wave",
          "390626450",
          "Lfo Waveform",
          0,
          kind = "menu",
          needs = {
            {
              "Pitch and Volume of the LFO are 0",
              { "1925382865", ">", 0 },
              { "413850804", ">", 0 },
            },
          },
        },
      },
      {
        "Filter",
        { "Cutoff", "798419949", "Cutoff", 1 },
        {
          "Resonance",
          "157452366",
          "Resonance",
          0,
          needs = { below("798419949", 1, "the filter is wide open. Turn down Cutoff first") },
        },
      },
      {
        "Output",
        { "Transpose", "1052964665", "Transpose", 0.5 },
        { "Volume", "1141971201", "Output", 1 },
      },
    },
  },
  {
    name = "Vital",
    keys = "vital",
    groups = {
      {
        "Macros",
        { "Macro 1", "49618", "Macro 1", 0 },
        { "Macro 2", "49619", "Macro 2", 0 },
        { "Macro 3", "49620", "Macro 3", 0 },
        { "Macro 4", "49621", "Macro 4", 0 },
      },
      {
        "Oscillator",
        { "Wave", "50833", "Oscillator 1 Wave Frame", 0 },
        { "Level", "50797", "Oscillator 1 Level", 0.7071 },
        { "Voices", "50832", "Oscillator 1 Unison Voices", 0 },
        {
          "Detune",
          "50831",
          "Oscillator 1 Unison Detune",
          0.4472,
          needs = { above("50832", 0.01, "there is one voice only. Turn up Voices first") },
        },
      },
      {
        "Filter",
        { "Filter 1", "48660", "Filter 1 Switch", 0, kind = "switch" },
        {
          "Cutoff",
          "48629",
          "Filter 1 Cutoff",
          0.4062,
          needs = { above("48660", 0.5, "Filter 1 is off") },
        },
        {
          "Resonance",
          "48661",
          "Filter 1 Resonance",
          0.5,
          needs = { above("48660", 0.5, "Filter 1 is off") },
        },
        {
          "Drive",
          "48630",
          "Filter 1 Drive",
          0,
          needs = { above("48660", 0.5, "Filter 1 is off") },
        },
      },
      {
        "Envelope",
        { "Attack", "1668", "Envelope 1 Attack", 0.0629 },
        {
          "Decay",
          "1691",
          "Envelope 1 Decay",
          0.4204,
          needs = { below("1695", 1, SUSTAIN_IS_FULL) },
        },
        { "Sustain", "1695", "Envelope 1 Sustain", 1 },
        { "Release", "1693", "Envelope 1 Release", 0.2302 },
      },
      {
        "Effects",
        { "Chorus", "56", "Chorus Switch", 0, kind = "switch" },
        { "Delay", "1634", "Delay Switch", 0, kind = "switch" },
        { "Reverb", "51637", "Reverb Switch", 0, kind = "switch" },
        { "Volume", "51696", "Volume", 0.7397 },
      },
    },
  },
  {
    name = "Odin 2",
    keys = "odin2",
    groups = {
      {
        "Oscillators",
        { "Osc 1", "2044612646", "Osc1 Volume", 0.8333 },
        { "Octave", "2044605555", "Osc1 Octave", 0.5 },
        { "Semitones", "1105867387", "Osc1 Semitones", 0.5 },
        { "Drift", "2056164924", "Osc1 Drift", 0 },
      },
      {
        "Filter",
        { "Cutoff", "1489561359", "Filter1 Frequency", 1 },
        { "Resonance", "1364261161", "Filter1 Resonance", 0 },
        { "Env Amount", "1364248950", "Filter1 Envelope Amount", 0.5 },
        { "Saturation", "1020051241", "Filter1 Saturation", 0 },
      },
      {
        "Filter Envelope",
        {
          "Attack",
          "618527458",
          "FilterEnv Attack",
          0.1212,
          needs = { { "Env Amount is 0", { "1364248950", "~", 0.5 } } },
        },
        {
          "Decay",
          "1961922528",
          "FilterEnv Decay",
          0.4675,
          needs = { { "Env Amount is 0", { "1364248950", "~", 0.5 } } },
        },
      },
      {
        "Envelope",
        { "Attack", "1023200771", "AmpEnv Attack", 0.1212 },
        { "Decay", "1074418847", "AmpEnv Decay", 0.5 },
        { "Sustain", "477919688", "AmpEnv Sustain", 0.671 },
        { "Release", "1272922028", "AmpEnv Release", 0.1212 },
      },
      {
        "Output",
        { "Delay", "816162331", "Delay On", 0, kind = "switch" },
        { "Reverb", "389898092", "Reverb On", 0, kind = "switch" },
        { "Glide", "98444197", "Glide", 0 },
        { "Volume", "1066216034", "Master", 0.6935 },
      },
    },
  },
  {
    name = "TAL U-NO-LX",
    keys = "talunolxv2 talunolx",
    groups = {
      {
        "Oscillator",
        { "Pulse", "4", "dco pulse enabled", 0, kind = "switch" },
        { "Saw", "5", "dco saw enabled", 1, kind = "switch" },
        { "Sub", "7", "dco sub osc volume", 1 },
        { "Noise", "8", "dco noise volume", 0 },
      },
      {
        "Filter",
        { "Cutoff", "10", "filter cutoff", 1 },
        { "Resonance", "11", "filter resonance", 0 },
        {
          "Env Amount",
          "13",
          "filter env",
          0,
          needs = {
            {
              "the filter is wide open. Turn down Cutoff first",
              { "10", "<", 1 },
              { "12", "<", 0.5 },
            },
          },
        },
        {
          "LFO",
          "14",
          "filter modulation",
          0,
          needs = { below("10", 1, "the filter is wide open. Turn down Cutoff first") },
        },
      },
      {
        "Envelope",
        { "Volume Env", "19", "vca mode", 0, kind = "switch" },
        {
          "Attack",
          "20",
          "attack",
          0,
          needs = {
            {
              "the volume follows the key only (GATE). Turn on Volume Env first",
              { "19", ">", 0.5 },
              { "13", ">", 0 },
            },
          },
        },
        {
          "Decay",
          "21",
          "decay",
          0,
          needs = {
            {
              "the volume follows the key only (GATE). Turn on Volume Env first",
              { "19", ">", 0.5 },
              { "13", ">", 0 },
            },
            below("22", 1, SUSTAIN_IS_FULL),
          },
        },
        {
          "Sustain",
          "22",
          "sustain",
          1,
          needs = {
            {
              "the volume follows the key only (GATE). Turn on Volume Env first",
              { "19", ">", 0.5 },
              { "13", ">", 0 },
            },
          },
        },
        {
          "Release",
          "23",
          "release",
          0,
          needs = {
            {
              "the volume follows the key only (GATE). Turn on Volume Env first",
              { "19", ">", 0.5 },
              { "13", ">", 0 },
            },
          },
        },
      },
      {
        "LFO",
        {
          "Rate",
          "24",
          "lfo rate",
          0.5,
          needs = {
            {
              "Vibrato and the LFO of the filter are 0",
              { "1", ">", 0 },
              { "14", ">", 0 },
              { "2", ">", 0 },
            },
          },
        },
        { "Vibrato", "1", "dco lfo value", 0 },
      },
      {
        "Output",
        { "Chorus I", "30", "chorus 1", 0, kind = "switch" },
        { "Chorus II", "31", "chorus 2", 0, kind = "switch" },
        {
          "Portamento",
          "43",
          "portamento intensity",
          0,
          more = { { "42", "portamento mode", 1 } },
        },
        { "Volume", "16", "master volume", 0.5 },
      },
    },
  },
  {
    name = "Six Sines",
    keys = "sixsines sixsinessevenouts",
    groups = {
      {
        "Operators",
        { "OP 1", "20000", "Op 1 Mixer Level", 1 },
        {
          "OP 2",
          "20100",
          "Op 2 Mixer Level",
          0,
          more = { { "1751", "Op 2 Source Active", 1 }, { "20101", "Op 2 Mixer Active", 1 } },
        },
        {
          "OP 3",
          "20200",
          "Op 3 Mixer Level",
          0,
          more = { { "2001", "Op 3 Source Active", 1 }, { "20201", "Op 3 Mixer Active", 1 } },
        },
        {
          "OP 4",
          "20300",
          "Op 4 Mixer Level",
          0,
          more = { { "2251", "Op 4 Source Active", 1 }, { "20301", "Op 4 Mixer Active", 1 } },
        },
        {
          "OP 5",
          "20400",
          "Op 5 Mixer Level",
          0,
          more = { { "2501", "Op 5 Source Active", 1 }, { "20401", "Op 5 Mixer Active", 1 } },
        },
        {
          "OP 6",
          "20500",
          "Op 6 Mixer Level",
          0,
          more = { { "2751", "Op 6 Source Active", 1 }, { "20501", "Op 6 Mixer Active", 1 } },
        },
      },
      {
        "Envelope",
        { "Attack", "503", "Main Env Attack", 0.05 },
        { "Decay", "505", "Main Env Decay", 0.3 },
        { "Sustain", "506", "Main Env Sustain", 0.7 },
        { "Release", "507", "Main Env Release", 0.4 },
      },
      {
        "Tone",
        { "High Pass", "555", "Main High Pass", 0 },
        { "Low Pass", "552", "Main Low Pass", 0 },
        { "Saturation", "550", "Main Saturation Type", 0, kind = "menu" },
        {
          "Drive",
          "551",
          "Main Saturation Drive",
          0,
          needs = { above("550", 0.1, "Saturation is off. Choose a type first") },
        },
        { "Velocity", "522", "Main Velocity Sensitivity", 0.2 },
      },
      {
        "Output",
        { "Voices", "530", "Main Unison Voice Count", 0 },
        { "Pan", "537", "Main Pan", 0.5 },
        {
          "Portamento",
          "528",
          "Main Portamento Time",
          0,
          needs = { above("523", 0.1, "Six Sines glides in Mono and Legato only") },
        },
        { "Volume", "500", "Main Level", 1 },
      },
    },
  },
  -- our own MIDI effects. The ident of a control is the number of its slider - 1
  {
    name = "Arpeggiator (ReaPertino)",
    keys = "arpeggiatorreapertino",
    groups = {
      {
        "Arpeggio",
        { "Rate", "1", "Rate", 0.7273, kind = "menu" },
        { "Order", "2", "Order", 0, kind = "menu" },
        { "Range", "3", "Range", 0 },
        { "Latch", "10", "Latch", 0, kind = "menu" },
      },
      {
        "Feel",
        { "Length", "5", "Length (%)", 0.5302 },
        { "Swing", "6", "Swing (%)", 0 },
      },
      {
        "Velocity",
        { "As Played", "7", "Key Velocity (%)", 1 },
        { "Fixed", "8", "Fixed Velocity", 0.7857 },
        { "Random", "9", "Random (%)", 0 },
      },
    },
  },
  {
    name = "Chord Trigger (ReaPertino)",
    keys = "chordtriggerreapertino",
    groups = {
      {
        "Chord",
        { "Mode", "1", "Mode", 0, kind = "switch" },
        { "Chord", "2", "Chord", 0.1667, kind = "menu" },
        { "Transpose", "5", "Transpose (semitones)", 0.5 },
      },
    },
  },
  {
    name = "Transposer (ReaPertino)",
    keys = "transposerreapertino",
    groups = {
      {
        "Transpose",
        { "Transpose", "1", "Transpose (semitones)", 0.5 },
        { "Root", "2", "Root", 0, kind = "menu" },
        { "Scale", "3", "Scale", 0, kind = "menu" },
      },
    },
  },
  {
    name = "Velocity Processor (ReaPertino)",
    keys = "velocityprocessorreapertino",
    groups = {
      { "Velocity", { "Mode", "1", "Mode", 0, kind = "menu" } },
      {
        "Compress/Expand",
        { "Threshold", "3", "Threshold", 0.5 },
        { "Ratio", "4", "Ratio", 0.1837 },
        { "Make-Up", "5", "Make-Up", 0.5 },
      },
      {
        "Value/Range",
        { "Lowest", "6", "Lowest", 0 },
        { "Highest", "7", "Highest", 1 },
      },
      {
        "Add/Scale",
        { "Add", "8", "Add", 0.5 },
        { "Scale", "9", "Scale (%)", 0.25 },
      },
      { "Chance", { "Random", "10", "Random (%)", 0 } },
    },
  },
  {
    name = "ReaComp",
    keys = "reacomp",
    groups = {
      {
        "Compressor",
        { "Threshold", "_Threshold", "Threshold", 0.5 },
        { "Ratio", "_Ratio", "Ratio", 0.0303, curve = 3 },
        { "Attack", "_Attack", "Attack", 0.006, curve = 2 },
        { "Release", "_Release", "Release", 0.02, curve = 2 },
      },
      {
        "Detector",
        { "Knee", "_Knee", "Knee", 0 },
        { "RMS Size", "_RMS_size", "RMS size", 0.005, curve = 2 },
        { "Auto Release", "_Auto_Release", "Auto Release", 0, kind = "switch" },
        { "Auto Gain", "_Auto_Make_Up_Gain", "Auto Make Up Gain", 0, kind = "switch" },
      },
      { "Output", { "Dry", "_Dry", "Dry", 0 }, { "Wet", "_Wet", "Wet", 0.5 } },
    },
  },
  {
    name = "ReaDelay",
    keys = "readelay",
    groups = {
      {
        "Delay",
        { "Time", "_1__Length__time_", "1: Length (time)", 0, curve = 3 },
        { "Notes", "_1__Length__musical_", "1: Length (musical)", 0.0078, curve = 3 },
        { "Feedback", "_1__Feedback", "1: Feedback", 0 },
        { "Width", "_1__Stereo_width", "1: Stereo width", 1 },
      },
      {
        "Tone",
        { "Low Cut", "_1__Hipass", "1: Hipass", 0, curve = 3 },
        { "High Cut", "_1__Lowpass", "1: Lowpass", 1, curve = 3 },
      },
      { "Output", { "Dry", "_Dry", "Dry", 0.5 }, { "Wet", "_Wet", "Wet", 0.25 } },
    },
  },
  {
    name = "ReaVerbate",
    keys = "reaverbate",
    groups = {
      {
        "Reverb",
        { "Room Size", "_Room_size", "Room size", 0.2941 },
        { "Dampening", "_Dampening", "Dampening", 0.5 },
        { "Predelay", "_Delay", "Delay", 0, curve = 2 },
        { "Width", "_Width", "Width", 1 },
      },
      {
        "Tone",
        { "Low Cut", "_Hipass", "Hipass", 0, curve = 3 },
        { "High Cut", "_Lowpass", "Lowpass", 1, curve = 3 },
      },
      { "Output", { "Dry", "_Dry", "Dry", 0.5 }, { "Wet", "_Wet", "Wet", 0.25 } },
    },
  },
  {
    name = "ReaGate",
    keys = "reagate",
    groups = {
      {
        "Gate",
        { "Threshold", "_Threshold", "Threshold", 0 },
        { "Hysteresis", "_Hysteresis", "Hysteresis", 0.5 },
        { "Attack", "_Attack", "Attack", 0.006, curve = 2 },
        { "Hold", "_Hold", "Hold", 0, curve = 2 },
        { "Release", "_Release", "Release", 0.02, curve = 2 },
        { "Pre-open", "_Pre_open", "Pre-open", 0, curve = 2 },
      },
      { "Output", { "Dry", "_Dry", "Dry", 0 }, { "Wet", "_Wet", "Wet", 0.5 } },
    },
  },
  {
    name = "ReaLimit",
    keys = "realimit",
    groups = {
      {
        "Limiter",
        { "Threshold", "_Threshold", "Threshold", 0.8333 },
        { "Ceiling", "_Ceiling", "Ceiling", 1 },
        { "Release", "_Release", "Release", 0.3548 },
      },
    },
  },
  {
    name = "ReaPitch",
    keys = "reapitch",
    groups = {
      {
        "Pitch",
        { "Semitones", "_1__Shift__semitones_", "1: Shift (semitones)", 0.5 },
        { "Cents", "_1__Shift__cents_", "1: Shift (cents)", 0.5 },
        { "Formant", "_1__Formant_adjust__semitones_", "1: Formant adjust (semitones)", 0.5 },
        { "Octave", "_1__Shift__oct_", "1: Shift (oct)", 0.5 },
      },
      { "Output", { "Dry", "_Dry", "Dry", 0 }, { "Wet", "_Wet", "Wet", 0.5 } },
    },
  },
  {
    name = "ReaSynth",
    keys = "reasynth",
    groups = {
      {
        "Oscillator",
        { "Square", "_Square_mix", "Square mix", 0 },
        { "Saw", "_Saw_mix", "Saw mix", 0 },
        { "Triangle", "_Triangle_mix", "Triangle mix", 0 },
        {
          "Pulse Width",
          "_Pulse_Width",
          "Pulse Width",
          1,
          needs = { above("_Square_mix", 0, "Square is 0") },
        },
      },
      {
        "Envelope",
        { "Attack", "_Attack", "Attack", 0.0006, curve = 2 },
        {
          "Decay",
          "_Decay",
          "Decay",
          0.0666,
          curve = 2,
          needs = { { SUSTAIN_IS_FULL, { "_Sustain", "~", 0.5 } } },
        },
        { "Sustain", "_Sustain", "Sustain", 0.5 },
        { "Release", "_Release", "Release", 0.0016, curve = 2 },
      },
      {
        "Output",
        { "Portamento", "_Portamento", "Portamento", 0, curve = 2 },
        { "Volume", "_Volume", "Volume", 0.2506 },
      },
    },
  },
  {
    name = "ReaSamplOmatic5000",
    keys = "reasamplomatic5000",
    groups = {
      {
        "Sample",
        { "Start", "_Sample_start_offset", "Sample start offset", 0 },
        { "End", "_Sample_end_offset", "Sample end offset", 1 },
        { "Pitch", "_Pitch_adjust", "Pitch adjust", 0.5 },
        { "Loop", "_Loop__requires_note_offs_", "Loop (requires note-offs)", 0, kind = "switch" },
      },
      {
        "Envelope",
        { "Attack", "_Attack", "Attack", 0.0005, curve = 2 },
        { "Decay", "_Decay", "Decay", 0.016, curve = 2 },
        { "Sustain", "_Sustain", "Sustain", 0.5 },
        { "Release", "_Release", "Release", 0.0005, curve = 2 },
      },
      { "Output", { "Pan", "_Pan", "Pan", 0.5 }, { "Volume", "_Volume", "Volume", 0.5 } },
    },
  },
  {
    name = "Surge XT Effects",
    keys = "surgexteffects",
    groups = {
      {
        "Effect",
        { "Type", "887087884", "FX Type", 0, kind = "menu" },
        { "", "720135338", "Input Channel", 0, live = "" },
        { "", "720135339", "Delay Time Left", 0, live = "" },
        { "", "720135340", "Delay Time Right", 0, live = "" },
        { "", "720135341", "Feedback/EQ Feedback", 0, live = "" },
        { "", "720135342", "Feedback/EQ Crossfeed", 0, live = "" },
        { "", "720135343", "Feedback/EQ Low Cut", 0, live = "" },
        { "", "720135344", "Feedback/EQ High Cut", 0, live = "" },
        { "", "720135345", "Modulation Rate", 0, live = "" },
        { "", "720135346", "Modulation Depth", 0, live = "" },
        { "", "720135347", "Output Width", 0, live = "" },
        { "", "849359077", "Output Mix", 0, live = "" },
        { "", "849359078", "- -", 0, live = "" },
      },
    },
  },
  {
    name = "Dragonfly Hall Reverb",
    keys = "dragonflyhallreverb",
    groups = {
      {
        "Reverb",
        { "Size", "5", "Size", 0.28 },
        { "Decay", "17", "Decay", 0.1212, curve = 2 },
        { "Predelay", "7", "Predelay", 0.04 },
        { "Diffuse", "8", "Diffuse", 0.9 },
      },
      {
        "Tone",
        { "Low Cut", "9", "Low Cut", 0.02 },
        { "High Cut", "12", "High Cut", 0.44 },
        { "Low Decay", "11", "Low Mult", 0.4 },
        { "High Decay", "14", "High Mult", 0.3 },
      },
      { "Motion", { "Modulation", "19", "Modulation", 0.15 }, { "Width", "6", "Width", 0.5 } },
      {
        "Output",
        { "Dry", "2", "Dry Level", 0.8 },
        { "Early", "3", "Early Level", 0.1 },
        { "Late", "4", "Late Level", 0.2 },
        { "Early Send", "18", "Early Send", 0.2 },
      },
    },
  },
  {
    name = "Dragonfly Room Reverb",
    keys = "dragonflyroomreverb",
    groups = {
      {
        "Reverb",
        { "Size", "6", "Size", 0.1667 },
        { "Decay", "9", "Decay", 0.0303, curve = 2 },
        { "Predelay", "8", "Predelay", 0.08 },
        { "Diffuse", "10", "Diffuse", 0.7 },
      },
      {
        "Tone",
        { "Low Cut", "18", "Low Cut", 0.02 },
        { "High Cut", "13", "High Cut", 1 },
        { "Low Boost", "16", "Low Boost", 0.5 },
        { "Late Damp", "15", "Late Damp", 0.56 },
      },
      { "Motion", { "Wander", "12", "Wander", 0.4 }, { "Width", "7", "Width", 0.5 } },
      {
        "Output",
        { "Dry", "2", "Dry Level", 0.8 },
        { "Early", "3", "Early Level", 0.1 },
        { "Late", "5", "Late Level", 0.2 },
        { "Early Send", "4", "Early Send", 0.2 },
      },
    },
  },
  {
    name = "Dragonfly Plate Reverb",
    keys = "dragonflyplatereverb",
    groups = {
      {
        "Reverb",
        { "Algorithm", "4", "Algorithm", 0.5, kind = "menu" },
        { "Decay", "7", "Decay", 0.0303, curve = 2 },
        { "Predelay", "6", "Predelay", 0 },
        { "Width", "5", "Width", 0.5 },
      },
      {
        "Tone",
        { "Low Cut", "8", "Low Cut", 1 },
        { "High Cut", "9", "High Cut", 1 },
        { "Dampen", "10", "Dampen", 0.8 },
      },
      { "Output", { "Dry", "2", "Dry Level", 0.8 }, { "Wet", "3", "Wet Level", 0.2 } },
    },
  },
  {
    name = "Dragonfly Early Reflections",
    keys = "dragonflyearlyreflections",
    groups = {
      {
        "Reflections",
        { "Program", "4", "Program", 0.2857, kind = "menu" },
        { "Size", "5", "Size", 0.2 },
        { "Width", "6", "Width", 0.5 },
      },
      { "Tone", { "Low Cut", "7", "Low Cut", 0.25 }, { "High Cut", "8", "High Cut", 0.6 } },
      { "Output", { "Dry", "2", "Dry Level", 0.8 }, { "Wet", "3", "Wet Level", 0.2 } },
    },
  },
  {
    name = "CHOW Tape Model",
    keys = "chowtapemodel",
    groups = {
      {
        "Input",
        { "Input", "963329572", "Input Gain", 0.8333 },
        { "Compression", "1547647128", "Compression Amount", 0 },
      },
      {
        "Tape",
        { "Drive", "95852938", "Tape Drive", 0.5 },
        { "Saturation", "113638", "Tape Saturation", 0.5 },
        { "Bias", "113126854", "Tape Bias", 0.5 },
        { "Speed", "109641799", "Tape Speed", 0.5 },
      },
      {
        "Tone",
        { "Bass", "920698966", "Tone Bass", 0.5 },
        { "Treble", "559037963", "Tone Treble", 0.5 },
      },
      {
        "Wow and Flutter",
        { "Wow", "893699875", "Wow Depth", 0 },
        { "Wow Rate", "167789696", "Wow Rate", 0.25 },
        { "Flutter", "95472323", "Flutter Depth", 0 },
        { "Flutter Rate", "3493088", "Flutter Rate", 0.3 },
      },
      {
        "Output",
        { "Dry/Wet", "824435163", "Dry/Wet", 1 },
        { "Output", "1041081293", "Output Gain", 0.5 },
      },
    },
  },
}
