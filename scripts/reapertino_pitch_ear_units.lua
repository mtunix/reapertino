-- The measures all parts of the ear of Flex Pitch use. A part of reapertino_pitch_ear.lua.
local log = math.log
local units = {}

units.FRAME = 0.005 -- seconds from one frame to the next
units.BLOCK = 1024 -- frames that are heard and remembered together, about 5 s
units.SEEN = 6 -- the partials are looked at in each sixth frame only

-- A file of floating point numbers can hold broken samples: no number at all, infinite, or absurdly
-- large. What is beyond this counts as silence
units.BROKEN = 64

-- a power p is DECIBEL * log(p) dB
units.DECIBEL = 10 / log(10)
-- a frequency that is x times higher is OCTAVE * log(x) semitones higher
units.OCTAVE = 12 / log(2)

-- pitches are MIDI numbers with a fraction
local A4, A4_HZ = 69, 440

function units.pitch_of(hz)
  return A4 + units.OCTAVE * log(hz / A4_HZ)
end

function units.frequency_of(pitch)
  return A4_HZ * 2 ^ ((pitch - A4) / 12)
end

return units
