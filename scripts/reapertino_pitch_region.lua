-- Flex Pitch in the project: reads a region and writes one. Which notes it has and where they go says
-- reapertino_pitch_engine.lua, how it sounds effects/reapertino_voice.jsfx.
--
-- The region gets one effect, "ReaPertino Voice", and envelopes for its controls: how far each moment
-- is shifted, which pitch was sung there, formants and loudness. The envelopes run in the time of the
-- region, not in that of the file: with stretch markers of Flex Time they are written anew (R.follow).
-- The take remembers the notes and the settings.
--
--     local R = dofile(HERE .. "reapertino_pitch_region.lua")(E, F)  -- both engines, Pitch and Time
--     local doc, why = R.read(item)
--     U.change(name, function() return (R.write(doc, E.curve(track, doc.notes, doc.set), track)) end, 4)
--
-- What R.read gives:
--   it, tk, src       item, take and source
--   pos, len          the region in the project, seconds
--   rate, start       play rate of the take, and where it begins in the source
--   size              length of the source
--   channels          the channels of it that are played, nil: all (F.channels_of)
--   now               its stretch markers as a map (F.markers)
--   from, to          what it plays of the source
--   loop              true when it really goes round. rounds: seconds to add for each round
--   heard(note)       from where to where a note is heard, seconds in the source: a loop may cut it
--   place(time)       project time -> seconds in the source, behind its end in a loop
--   time(place)       and back
--   fold(place)       the same place in the first round
--   tune              how far the region is transposed, semitones
--   part              see reapertino_pitch_region_source.lua
--   set, notes        see reapertino_pitch_notes.lua. notes: nil when nothing is remembered
--   text              what the take remembers, or nil
--   strange           true: it was remembered for another file
-- The panel adds track, changed: somebody else has edited the envelopes, and heard_from, heard_to: what
-- the ear has heard of the source.
--
-- The parts:
--   reapertino_pitch_effect.lua         the effect and its envelopes
--   reapertino_pitch_region_find.lua    which regions, and has anything changed about them?
--   reapertino_pitch_region_source.lua  which part of a file a region plays
--   reapertino_pitch_region_read.lua    reads one
--   reapertino_pitch_region_write.lua   writes one, goes along with Flex Time, and fills in what was pulled
--                                       out
--   reapertino_pitch_region_midi.lua    a MIDI track with its notes
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

-- E: reapertino_pitch_engine.lua, F: reapertino_flex_engine.lua, for the stretch markers
return function(E, F)
  -- Each part is loaded once, and gets this function to load others
  local loaded = {}
  local function part(name)
    if not loaded[name] then
      loaded[name] = assert(loadfile(HERE .. "reapertino_pitch_" .. name .. ".lua"))(part, E, F)
    end
    return loaded[name]
  end
  local find, read, write = part("region_find"), part("region_read"), part("region_write")
  local midi = part("region_midi")

  return {
    -- which regions
    key = find.key, -- (): the key of the project
    pick = find.pick, -- (time): the regions that are shown, or none and why
    sign = find.sign, -- (time): a text that changes when something has changed
    guid = find.guid, -- (item)
    who = find.who, -- (doc): which sound it is, as text

    -- one of them
    read = read.region, -- (item): a doc, or nil and why not
    there = read.is_there, -- (doc)
    blocked = read.blocked, -- (doc): why it cannot be changed, or nil
    name = read.name, -- (doc)
    colour = read.colour, -- (doc)
    track = read.track, -- (doc, track): the curve of the ear as this region is heard

    -- writing. Each gives true, or false and why not. The caller makes the undo step
    write = write.region, -- (doc, curve, track)
    clear = write.clear, -- (doc): as it was before Flex Pitch
    midi = midi.make, -- (doc, notes, track): a new track with the notes
    same = write.is_same, -- (doc, curve, track): does the region sound like this?

    -- it was pulled out behind what was written: reapertino_pitch_pulled.lua
    is_short = write.is_short, -- (doc)
    merge = write.merge, -- (doc, found): its notes, and those the ear has found beside them
    fill = write.fill, -- (doc, found, track)

    -- Flex Time changes something
    before = write.before, -- (items): first this
    follow = write.follow, -- (what it gave): and then this
  }
end
