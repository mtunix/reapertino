-- Which part of a file a region plays. The notes of a region are remembered in seconds of that part.
-- A part of reapertino_pitch_region.lua.
local r = reaper
local sources = {}

-- where a take remembers its notes: what reapertino_pitch_text.lua makes, with "tune=...|part=...|" in
-- front, how the region was transposed and which part of the file it was
sources.MEMORY = "P_EXT:reapertino_pitch"

-- "1": the envelope of the pitch has a point at both ends of what was written, see write.is_short in
-- reapertino_pitch_region_write.lua. What an older version has written does not have it
sources.HAS_ENDS = "P_EXT:reapertino_pitch_ends"

-- seconds: files whose length differs by more are not the same
local SAME_LENGTH = 0.02

-- the source of the file, below all sections
function sources.root(source)
  while true do
    local parent = r.GetMediaSourceParent(source)
    if not parent then
      return source
    end
    source = parent
  end
end

-- {length = of the file, from = where the part begins, size = how long it is, is_reversed}
function sources.part(source)
  local is_section, from, size, is_reversed = r.PCM_Source_GetSectionInfo(source)
  local length = r.GetMediaSourceLength(sources.root(source)) or 0
  local whole = r.GetMediaSourceLength(source) or 0
  if not is_section then
    return { length = length, from = 0, size = whole, is_reversed = false }
  end
  return {
    length = length,
    from = from,
    size = size > 0 and size or whole,
    is_reversed = is_reversed or false,
  }
end

function sources.part_text(part)
  local reversed = part.is_reversed and 1 or 0
  return ("%.6f:%.6f:%.6f:%d"):format(part.length, part.from, part.size, reversed)
end

-- a part out of its text, or nil
function sources.part_of_text(text)
  local length, from, size, reversed = text:match("^([^:]+):([^:]+):([^:]+):(%d)$")
  length, from, size = tonumber(length), tonumber(from), tonumber(size)
  if length and from and size then
    return { length = length, from = from, size = size, is_reversed = reversed == "1" }
  end
end

-- Puts notes of another part of the same file where they are in this one. nil: it is another file. A
-- longer one of the same recording cannot be told from a stranger
function sources.carry_notes(notes, old, new)
  if math.abs(old.length - new.length) > SAME_LENGTH then
    return nil
  end
  if sources.part_text(old) == sources.part_text(new) then
    return notes
  end
  local function carry(time)
    local in_file = old.is_reversed and old.from + old.size - time or old.from + time
    return new.is_reversed and new.from + new.size - in_file or in_file - new.from
  end
  for _, note in ipairs(notes) do
    note.a, note.b = carry(note.a), carry(note.b)
    if note.a > note.b then
      note.a, note.b, note.t0, note.t1 = note.b, note.a, note.t1, note.t0
    end
  end
  table.sort(notes, function(x, y)
    return x.a < y.a
  end)
  return notes
end

return sources
