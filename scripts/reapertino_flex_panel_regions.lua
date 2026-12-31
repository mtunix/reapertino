-- Which regions the Flex panel is for, and has anything changed about them? A part of
-- reapertino_panel_flex.lua.
local r = reaper

-- so many selected regions are not looked at 16 times a second, but only so often (seconds)
local MANY, MANY_EVERY = 100, 0.6
-- the markers are read again when the project has changed, and so often in any case
local MARKERS_EVERY = 0.7

-- I_FREEMODE of a track with fixed lanes
local FIXED_LANES = 2

-- REAPER's switches that lock regions: Options: Toggle locking, Locking: Toggle full item locking
-- mode, Locking: Toggle item stretch marker locking mode
local LOCKS = { 1135, 40576, 41854 }

return function(panel)
  local F = panel.engine
  local regions = {}

  local function item_value(item, name)
    return r.GetMediaItemInfo_Value(item, name)
  end

  -- the take of a region when it has audio, else nil
  function regions.audio_take(item)
    local take = r.GetActiveTake(item)
    if take and not r.TakeIsMIDI(take) and r.GetMediaItemTake_Source(take) then
      return take
    end
  end

  -- ---------------- The selection ----------------
  local function current_track()
    local track = r.GetLastTouchedTrack()
    if panel.is_alive(track, "MediaTrack*") and r.IsTrackSelected(track) then
      return track
    end
    return r.GetSelectedTrack2(0, 0, false)
  end

  -- the region under the playhead on the selected track, one with audio before all others
  local function region_at_playhead()
    local track, time = current_track(), panel.playhead() + 1e-7
    if not track then
      return nil
    end
    local has_lanes = r.GetMediaTrackInfo_Value(track, "I_FREEMODE") == FIXED_LANES
    local found
    for i = 0, r.CountTrackMediaItems(track) - 1 do
      local item = r.GetTrackMediaItem(track, i)
      local first = item_value(item, "D_POSITION")
      if first > time then
        break
      end
      local is_there = first + item_value(item, "D_LENGTH") > time
      local is_heard = not (has_lanes and item_value(item, "C_LANEPLAYS") <= 0)
      if is_there and is_heard and (regions.audio_take(item) or not found) then
        found = item
      end
    end
    return found
  end

  -- What the panel is for now, a list of sets as the engine sorts them. Without any: nil and a
  -- sentence. With many hundred regions, and as long as nothing happened in the project, the last
  -- answer is good for a while; is_command: a command always asks
  local last_count, last_change, last_time
  function regions.find(is_command)
    local count = r.CountSelectedMediaItems(0)
    local change, time = r.GetProjectStateChangeCount(0), r.time_precise()
    if
      count > MANY
      and panel.sets
      and not is_command
      and count == last_count
      and change == last_change
      and time < last_time + MANY_EVERY
    then
      return panel.sets
    end
    last_count, last_change, last_time = count, change, time
    local items = panel.ui.hidden_regions.selected()
    if #items == 0 then
      items[1] = region_at_playhead()
    end
    local sets, why = F.sets(items)
    panel.left_out = why
    if #sets == 0 then
      return nil, why or "Select an audio region to see its timing."
    end
    return sets
  end

  -- ---------------- What they are ----------------
  -- Which recording this is and which channels of it are played, as text. The addresses alone do not tell: REAPER gives those of a
  -- deleted region to the next one
  function regions.sound_id(take)
    local source = r.GetMediaItemTake_Source(take)
    local file_source = source
    while file_source do
      local parent = r.GetMediaSourceParent(file_source)
      if not parent then
        break
      end
      file_source = parent
    end
    local _, guid = r.GetSetMediaItemTakeInfo_String(take, "GUID", "", false)
    return table.concat({
      tostring(take),
      tostring(source),
      guid,
      file_source and r.GetMediaSourceFileName(file_source, "") or "",
      source and r.GetMediaSourceLength(source) or 0,
      r.GetMediaItemTakeInfo_Value(take, "I_CHANMODE"),
    }, " ")
  end

  local function region_text(item)
    local take, track = r.GetActiveTake(item), r.GetMediaItemTrack(item)
    return ("%s %s %.9g %.9g %.9g %.9g %g %g %g %d %d"):format(
      tostring(item),
      regions.sound_id(take),
      item_value(item, "D_POSITION"),
      item_value(item, "D_LENGTH"),
      r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE"),
      r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS"),
      item_value(item, "C_LOCK"),
      item_value(item, "B_LOOPSRC"),
      r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT"),
      r.GetDisplayedMediaItemColor2(item, take),
      r.GetTakeNumStretchMarkers(take)
    )
  end

  -- the stretch markers of a take and what Flex remembers about it
  local function markers_text(item)
    local take, sum = r.GetActiveTake(item), 0
    for i = 0, r.GetTakeNumStretchMarkers(take) - 1 do
      local _, place, source = r.GetTakeStretchMarker(take, i)
      sum = (sum * 31 + place * 7 + source * 13 + r.GetTakeStretchMarkerSlope(take, i)) % 1e9
    end
    local _, memory = r.GetSetMediaItemTakeInfo_String(take, "P_EXT:reapertino_flex", "", false)
    return ("%.6f "):format(sum) .. memory
  end

  -- the tempo under a region
  local function tempo_text(item)
    local first = item_value(item, "D_POSITION")
    local last = first + item_value(item, "D_LENGTH")
    return ("%d %.9g %.9g %.9g"):format(
      r.CountTempoTimeSigMarkers(0),
      r.TimeMap2_timeToQN(0, first),
      r.TimeMap2_timeToQN(0, (first + last) / 2),
      r.TimeMap2_timeToQN(0, last)
    )
  end

  -- A text with all that is shown of a set. When it changes, the set must be read again. The
  -- markers are read only when the project has changed, and now and then
  local slow_text, slow_change, slow_time, slow_for = "", nil, 0, nil
  function regions.signature(set)
    if type(set) ~= "table" then
      return ""
    end
    local lines, names = { tostring(set.frozen) }, {}
    for _, action in ipairs(LOCKS) do
      lines[#lines + 1] = r.GetToggleCommandState(action)
    end
    for i, item in ipairs(set) do
      lines[#lines + 1] = region_text(item)
      names[i] = r.GetTakeName(r.GetActiveTake(item))
    end
    local text = table.concat(lines, "\n") .. table.concat(names, "\n")

    local change, time = r.GetProjectStateChangeCount(0), r.time_precise()
    if change ~= slow_change or slow_for ~= text or time > slow_time + MARKERS_EVERY then
      slow_change, slow_time, slow_for = change, time, text
      local slow = {}
      for i, item in ipairs(set) do
        slow[i] = markers_text(item)
      end
      slow[#slow + 1] = tempo_text(set[1])
      slow_text = table.concat(slow, "\n")
    end
    return text .. "\n" .. slow_text
  end

  -- the state of the project (its change count) when the markers and the tempo were read
  function regions.change_read()
    return slow_change
  end

  return regions
end
