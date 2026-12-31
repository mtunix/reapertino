-- The places of the plug-ins in the mixer: MIDI effects from the first slot on, the instrument
-- behind them but never in the first slot, then the Audio FX without gaps. Loaded by
-- reapertino_plugins.lua, which passes its table, as plugins.slots.
--
-- One effect stands in front of all others: the one that plays the cells of Live Loops, see
-- reapertino_live_link.lua. Behind another one it would play past that one. On a track with a MIDI
-- input it has the first slot, and MIDI FX begins in the second.
--
-- REAPER draws one list for all plug-ins. From 7.75 on the list may have empty slots, with the
-- option "Allow empty slots in TCP/MCP FX lists". A plug-in keeps a wish for its slot, its
-- "slot_hint", in the project. It stands there, or right behind the plug-in before it when that one
-- is further down already. Without a wish it always follows the one before it.
--
-- Sorting writes these wishes and nothing else: the order of the plug-ins, their settings, bypass
-- and automation are not touched. It is called when ReaPertino adds or moves a plug-in, inside of
-- the undo step for that, and by a command. Never in the background: the user may leave a gap on
-- purpose.
--
-- The names in the empty slots are written by reapertino_mixer_names.lua.
local r = reaper

local ACTION_ALLOW_EMPTY_SLOTS = 40147 -- Options: Allow empty slots in TCP/MCP FX lists
local ACTION_GROUP_SENDS = 40267 -- Mixer: Group sends with (before/after) FX inserts

return function(plugins)
  local slots = {}

  -- Can the lists have empty slots? An older REAPER has no such option. One list for plug-ins and
  -- sends has no empty slots either
  function slots.on()
    return r.GetToggleCommandState(ACTION_ALLOW_EMPTY_SLOTS) == 1
      and r.GetToggleCommandState(ACTION_GROUP_SENDS) ~= 1
  end

  -- Is this the effect that plays the cells of Live Loops? text: the name of its file, or the name
  -- it calls itself: one that is offline has no other
  function slots.is_name_of_live_loops(text)
    return text:find("reapertino_live_loops.jsfx", 1, true) ~= nil
      or text:find("^JS: Live Loops %(ReaPertino%)") ~= nil
  end

  function slots.is_live_loops(track, index)
    return slots.is_name_of_live_loops(plugins.analyzer.identity(track, index))
  end

  -- the first place for the plug-ins of the user: 1 behind the effect of Live Loops, else 0
  function slots.first_place(track)
    return r.TrackFX_GetCount(track) > 0 and slots.is_live_loops(track, 0) and 1 or 0
  end

  local function has_midi_input(track)
    local MIDI = 4096
    local input = math.floor(r.GetMediaTrackInfo_Value(track, "I_RECINPUT"))
    return input >= 0 and input & MIDI ~= 0
  end

  -- What stands where on a track:
  --   first         the first place for the plug-ins of the user, see first_place()
  --   midi_effects  the place behind the MIDI effects: that of the instrument. Without an instrument
  --                 the first ones that are MIDI effects by their name count
  --   instrument    index of the instrument, nil without one
  --   above         how many slots belong to MIDI effects and the instrument, 0 on a track that has
  --                 only Audio FX
  function slots.places(track)
    local first = slots.first_place(track)
    local instrument = plugins.find_instrument(track, 0, r.TrackFX_GetCount(track) - 1)
    if instrument then
      return {
        first = first,
        midi_effects = instrument,
        instrument = instrument,
        above = math.max(first + 1, instrument) + 1,
      }
    end
    if track == r.GetMasterTrack(0) or not has_midi_input(track) then
      return { first = first, midi_effects = first, above = 0 }
    end
    local midi_effects = plugins.behind_midi_effects(track, 0)
    return {
      first = first,
      midi_effects = midi_effects,
      above = math.max(first + 1, midi_effects) + 1,
    }
  end

  -- The plug-ins of a track that count as neighbours, from first to last: their indexes. Every
  -- question "which one is next?" is asked here. An Analyzer belongs to the ReaEQ in front of it and
  -- does not count, and nothing moves past the effect of Live Loops
  function slots.that_count(track)
    local list = {}
    for _, index in ipairs(plugins.analyzer.plugins_of_user(track)) do
      if not slots.is_live_loops(track, index) then
        list[#list + 1] = index
      end
    end
    return list
  end

  -- Where a plug-in goes when it is moved past its neighbour. direction: -1 up, 1 down. Returns its
  -- own index and the new one for TrackFX_CopyToTrack, which is nil at the end of the list. The own
  -- one is another than the given one when that does not count: then it belongs to the one before
  function slots.past_neighbour(track, index, direction)
    if slots.is_live_loops(track, index) then
      return index, nil
    end
    local list = slots.that_count(track)
    local place = 0
    for i, other in ipairs(list) do
      if other <= index then
        place = i
      end
    end
    local own = list[place]
    if not own or not list[place + direction] then
      return own or index, nil
    elseif direction < 0 then
      return own, list[place - 1]
    end
    -- behind the neighbour and all that belongs to it, one less because the moved one is taken out
    return own, (list[place + 2] or r.TrackFX_GetCount(track)) - 1
  end

  -- the slot where a plug-in stands now, from 0
  function slots.slot_of(track, index)
    local _, slot = r.TrackFX_GetNamedConfigParm(track, index, "chain_index_to_slot")
    return math.tointeger(tonumber(slot))
  end

  -- the slot where it belongs
  local function right_slot(places, index)
    if index < places.midi_effects then
      return index
    elseif index == places.instrument then
      return places.above - 1
    end
    local before = places.midi_effects + (places.instrument and 1 or 0)
    return places.above + index - before
  end

  -- Puts the plug-ins of a track into their slots. Returns whether that changed anything. From the
  -- first to the last, because each one pushes those behind it. REAPER does not let a plug-in that is
  -- offline have another wish: it stays, and the others go behind it
  function slots.sort(track)
    if not slots.on() or plugins.frozen(track) then
      return false
    end
    local places = slots.places(track)
    local changed = false
    local before = -1
    for index = 0, r.TrackFX_GetCount(track) - 1 do
      local slot = math.max(right_slot(places, index), before + 1)
      if slots.slot_of(track, index) ~= slot then
        changed = r.TrackFX_SetNamedConfigParm(track, index, "slot_hint", tostring(slot)) or changed
      end
      before = slots.slot_of(track, index)
    end
    return changed
  end

  local function put_live_loops_first(track)
    for index = 1, r.TrackFX_GetCount(track) - 1 do
      if slots.is_live_loops(track, index) and slots.first_place(track) == 0 then
        r.TrackFX_CopyToTrack(track, index, track, 0, true)
        return
      end
    end
  end

  -- Every change of the plug-ins of a track by ReaPertino ends here, still inside of its undo step:
  -- after adding, moving, copying and deleting. First each Analyzer goes behind its ReaEQ again, and
  -- the effect of Live Loops to the front. Both have slots too, because REAPER shows them like any
  -- other plug-in
  function slots.settle(track)
    plugins.analyzer.settle()
    put_live_loops_first(track)
    slots.sort(track)
  end

  -- Adds a plug-in at this place among the others, or at the end when place is nil, and settles
  -- the track. Returns its index, nil when REAPER cannot load it
  function slots.add(track, name, place)
    local ALWAYS_NEW, MOVE = -1, true
    local index = r.TrackFX_AddByName(track, name, false, ALWAYS_NEW)
    if index < 0 then
      return nil
    end
    if place and place < index then
      r.TrackFX_CopyToTrack(track, index, track, place, MOVE)
      index = place
    end
    local guid = r.TrackFX_GetFXGUID(track, index)
    slots.settle(track)
    -- what follows another plug-in may have come in front of it
    while r.TrackFX_GetFXGUID(track, index) ~= guid and index < r.TrackFX_GetCount(track) do
      index = index + 1
    end
    return index
  end

  return slots
end
