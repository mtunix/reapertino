-- What the list editors show and how it is changed: the events of a MIDI region, regions, markers,
-- tempo changes, time signatures. No drawing here, the window is reapertino_panel_lists.lua.
--
-- This file only puts the parts together, all their functions are in one table:
--   reapertino_list_data_places.lua   bar, beat, division, tick; hours to frames; names of notes
--   reapertino_list_data_events.lua   the events of one MIDI region
--   reapertino_list_data_stream.lua   their byte stream, used by the events
--   reapertino_list_data_regions.lua  the regions of the project
--   reapertino_list_data_markers.lua  markers and arrangement markers
--   reapertino_list_data_tempo.lua    tempo changes, time signatures, the key
--
-- The caller makes the undo steps. A function that changes nothing returns false, and as second
-- value a sentence when something is in the way.
--
-- Rows are the lines of a list. Their short names mean the same in all lists:
--   q, e       start and end, in quarter notes from the start of the project
--   it, id, i  what the row stands for in REAPER: a media item, the GUID of a marker, the index
--              of a tempo marker
--   m, n, d    of a signature: its bar (from 0), upper and lower number
--   bpm, line  of a tempo: its value; true for a ramp to the next one
--   t, f       of a tempo or signature: its time in seconds and REAPER's flags of the marker
-- The rows of the event list are described in reapertino_list_data_stream.lua.
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")

local Data = {}
for _, part in ipairs({ "places", "events", "regions", "markers", "tempo" }) do
  for name, value in pairs(dofile(HERE .. "reapertino_list_data_" .. part .. ".lua")) do
    Data[name] = value
  end
end

-- How a row of the other lists is found again. Regions and markers carry an id, a signature is
-- known by its bar, a tempo by its place.
local function row_key(row, list)
  if row.it then
    return tostring(row.it)
  elseif row.id then
    return row.id
  elseif list == "signature" then
    return row.m
  end
  return ("%.5f"):format(row.q)
end

-- Rows as they are now, for an edit that began a while ago. nil when one of them is gone.
-- list: "regions", "marker", "tempo" or "signature"
function Data.current_rows(rows, list)
  local read = {
    regions = Data.regions,
    marker = Data.markers,
    tempo = Data.tempos,
    signature = Data.signatures,
  }
  local rows_now = {}
  for _, row in ipairs(read[list]()) do
    rows_now[row_key(row, list)] = row
  end
  local current = {}
  for i, row in ipairs(rows) do
    current[i] = rows_now[row_key(row, list)]
    if not current[i] then
      return
    end
  end
  return current
end

return Data
