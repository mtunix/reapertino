-- Smart Controls, part of the engine: the layouts that belong to a track, kept with it. Loaded by
-- reapertino_smart_engine.lua. How the text looks: reapertino_smart_engine_format.lua.
--
-- A record {guid, key, groups} belongs to the plug-in with its GUID and to no other: a new plug-in
-- never gets the layout of an old one, and a plug-in that comes back by Undo has its own.
-- Only a copy of a track is different: Duplicate Track, or copy and paste, gives new GUIDs to the
-- track and to all its plug-ins, but the text still names those of the original. Then the plug-ins
-- of both are laid beside each other, once.
local r = reaper
local max, min = math.max, math.min

-- where the text of a track stands. Saved projects have it, so it must stay
local TRACK_KEY = "P_EXT:reapertino_smart"
-- section of the project for the notes, see below. Must stay as well
local NOTES = "ReaPertinoSmartControls"
local MAX_KEPT_TEXTS = 60 -- of the texts whose check sum or records are remembered
local MAX_ALIGNED = 256 -- plug-ins of a track that are compared with those of its original

return function(E)
  local Plugins = E.plugins

  -- all tracks of the project, the master first
  local function all_tracks()
    local tracks = { r.GetMasterTrack(0) }
    for i = 0, r.CountTracks(0) - 1 do
      tracks[#tracks + 1] = r.GetTrack(0, i)
    end
    return tracks
  end

  -- ---------------- The text of a track, and its note ----------------
  -- What the user edits stands in the track, with an undo step. What only keeps it true (see
  -- E.watch) goes into a note of the project: REAPER would book a change of a track that has no step
  -- with the next click as "(Unknown action)", and Redo would be lost. A note counts as long as the
  -- track has the text that the note was made for, so Undo and Redo choose the right one by
  -- themselves. A note: check sum of the track's text, a space, the text that counts instead

  -- the check sum of a text: like FNV-1a, but 8 bytes at once, and a shift mixes the upper bits in
  local sums, sum_count = {}, 0
  local function check_sum(text)
    if sums[text] then
      return sums[text]
    end
    local hash = #text ~ 0x4BF29CE484222325
    local padded = text .. ("\0"):rep(-#text % 8)
    for i = 1, #padded, 8 do
      hash = (hash ~ hash >> 29 ~ string.unpack("<i8", padded, i)) * 0x100000001B3
    end
    if sum_count > MAX_KEPT_TEXTS then
      sums, sum_count = {}, 0
    end
    sums[text] = ("%016x"):format(hash)
    sum_count = sum_count + 1
    return sums[text]
  end

  local function track_text(track)
    local _, text = r.GetSetMediaTrackInfo_String(track, TRACK_KEY, "", false)
    return text or ""
  end

  -- the note of a track that has this text, or nil
  local function note_of(track, text)
    local _, note = r.GetProjExtState(0, NOTES, r.GetTrackGUID(track))
    if note == "" then
      return nil
    end
    local mark = check_sum(text) .. " "
    if note:sub(1, #mark) == mark then
      return note:sub(#mark + 1)
    end
  end

  -- the text that counts for a track
  function E.own_text(track)
    local text = track_text(track)
    return note_of(track, text) or text
  end
  local own_text = E.own_text

  -- ---------------- A copy of a track ----------------

  local function track_with_guid(guid)
    for _, track in ipairs(all_tracks()) do
      if r.GetTrackGUID(track) == guid then
        return track
      end
    end
  end

  -- Two lists of {guid, key}: finds the longest row of equal plug-ins that both have in the same
  -- order. -> {GUID in the first -> GUID in the second}, and how many
  local function align(first, second)
    local first_count, second_count = min(#first, MAX_ALIGNED), min(#second, MAX_ALIGNED)
    -- longest[i][j]: length of the longest row from first[i] and second[j] on
    local longest = {}
    for i = first_count + 1, 1, -1 do
      longest[i] = {}
      for j = second_count + 1, 1, -1 do
        if i > first_count or j > second_count then
          longest[i][j] = 0
        elseif first[i].key == second[j].key then
          longest[i][j] = longest[i + 1][j + 1] + 1
        else
          longest[i][j] = max(longest[i + 1][j], longest[i][j + 1])
        end
      end
    end
    local pairs_of_both, i, j = {}, 1, 1
    while i <= first_count and j <= second_count do
      if first[i].key == second[j].key and longest[i][j] == longest[i + 1][j + 1] + 1 then
        pairs_of_both[first[i].guid] = second[j].guid
        i, j = i + 1, j + 1
      elseif longest[i + 1][j] >= longest[i][j + 1] then
        i = i + 1
      else
        j = j + 1
      end
    end
    return pairs_of_both, longest[1][1]
  end

  -- are all these plug-ins in the chain?
  local function has_all(chain, plugins)
    local here = {}
    for _, plugin in ipairs(chain) do
      here[plugin.guid] = true
    end
    for _, plugin in ipairs(plugins) do
      if not here[plugin.guid] then
        return false
      end
    end
    return true
  end

  -- {GUID in the original -> GUID here} for a track whose text was written for another track.
  -- nil: it was written for this one
  local translations = {} -- "GUID of the copy/GUID of the original" -> such a table
  local function translation(track, records, chain)
    local track_guid = r.GetTrackGUID(track)
    if not records.owner or records.owner == track_guid then
      return nil
    end
    local id = track_guid .. "/" .. records.owner
    if translations[id] then
      return translations[id]
    end
    local written_order = records.seq
    if #written_order == 0 then
      written_order = records
    end
    local new_guids, count = align(written_order, chain)
    local original = track_with_guid(records.owner)
    if original then
      -- the present order of the original is newer than the text
      if not Plugins.frozen(original) then
        local present, present_count = align(E.chain(original), chain)
        if present_count >= count then
          new_guids = present
        end
      end
    elseif has_all(chain, written_order) then
      -- the track itself got a new GUID, its plug-ins kept theirs
      new_guids = {}
      for _, plugin in ipairs(written_order) do
        new_guids[plugin.guid] = plugin.guid
      end
    end
    if not Plugins.frozen(track) then
      translations[id] = new_guids
    end
    return new_guids
  end

  -- the records with other GUIDs. Those without a plug-in here are left out
  local function translate(records, new_guids)
    local translated = { seq = {}, copy = true }
    for _, record in ipairs(records) do
      local guid = new_guids[record.guid]
      if guid then
        local groups = E.copy(record.groups)
        for _, group in ipairs(groups) do
          for _, control in ipairs(group) do
            for _, target in ipairs(control.maps) do
              if target.guid then
                target.guid = new_guids[target.guid] or ""
              end
            end
          end
        end
        translated[#translated + 1] = { guid = guid, key = record.key, groups = groups }
      end
    end
    return translated
  end

  -- ---------------- The records of a track ----------------

  local texts_read, texts_read_count = {}, 0 -- text -> its records

  -- the records of a track, with the GUIDs that its plug-ins have here. Not to be changed
  function E.records(track, chain)
    local text = own_text(track)
    if text == "" then
      return { seq = {} }
    end
    local records = texts_read[text]
    if not records then
      if texts_read_count > MAX_KEPT_TEXTS then
        texts_read, texts_read_count = {}, 0
      end
      records = E.read_text(text)
      texts_read[text] = records
      texts_read_count = texts_read_count + 1
    end
    local new_guids = translation(track, records, chain)
    if not new_guids then
      return records
    end
    if records.translated_with ~= new_guids then
      records.translated_with = new_guids
      records.translated = translate(records, new_guids)
    end
    return records.translated
  end

  function E.record_of(records, guid)
    for _, record in ipairs(records) do
      if record.guid == guid then
        return record
      end
    end
  end

  local watched = {} -- what E.watch knows of the project, see there

  -- into the note of the project, without an undo step
  local function write_note(track, text)
    local in_track = track_text(track)
    if text == note_of(track, in_track) then
      return
    end
    for _, guid in ipairs(watched.gone or {}) do
      r.SetProjExtState(0, NOTES, guid, "")
    end
    watched.gone = nil
    r.SetProjExtState(0, NOTES, r.GetTrackGUID(track), check_sum(in_track) .. " " .. text)
  end

  -- Records as the text of this track. quietly: as its note, unless the track has this text already
  function E.write_records(track, records, chain, quietly)
    local text = ""
    if #records > 0 then
      text = E.write_text(records, r.GetTrackGUID(track), chain)
    end
    local in_track = track_text(track)
    if text ~= in_track then
      if quietly then
        write_note(track, text)
      else
        r.GetSetMediaTrackInfo_String(track, TRACK_KEY, text, true)
      end
    elseif note_of(track, in_track) then
      -- the track itself has the right text again
      r.SetProjExtState(0, NOTES, r.GetTrackGUID(track), "")
    end
  end

  -- The record of a plug-in that was moved here from another track. visit(track, its records,
  -- the record) is called for every track that has one, until it returns true; that record is
  -- returned. A copy of the other track names the same GUID, but means its own plug-in
  function E.record_elsewhere(track, guid, visit)
    local mark = "F " .. E.escape(guid)
    for _, other in ipairs(all_tracks()) do
      if other ~= track then
        local text = own_text(other)
        if text ~= "" and text:find(mark, 1, true) then
          local records = E.read_text(text)
          if not records.owner or records.owner == r.GetTrackGUID(other) then
            local record = E.record_of(records, guid)
            if record and visit(other, records, record) then
              return record
            end
          end
        end
      end
    end
  end

  -- ---------------- Keeping the texts true ----------------

  local function name_of(track)
    return select(2, r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false))
  end

  -- do both tracks have the same plug-ins with the same sound?
  local function same_sound(track, chain, other, other_chain)
    if #other_chain ~= #chain then
      return false
    end
    for i, plugin in ipairs(chain) do
      if
        other_chain[i].key ~= plugin.key
        or E.config(other, other_chain[i].fx, "vst_chunk")
          ~= E.config(track, plugin.fx, "vst_chunk")
      then
        return false
      end
    end
    return true
  end

  -- A copy of a track has only the text of the original, not its note. A new track with the same
  -- text, name, plug-ins and sound as one with a note is a copy of it, and gets a note as well. The
  -- nearest one above counts, because a copy comes below
  local function adopt_note(track, tracks)
    local text, chain = track_text(track), E.chain(track)
    if #chain == 0 or note_of(track, text) then
      return
    end
    if text ~= "" and E.read_text(text).owner == r.GetTrackGUID(track) then
      return
    end
    local original, original_chain
    local is_below = false
    for _, other in ipairs(tracks) do
      if other == track then
        is_below = true
      elseif
        not (is_below and original)
        and track_text(other) == text
        and (note_of(other, text) or "") ~= ""
        and name_of(other) == name_of(track)
        and not Plugins.frozen(other)
      then
        local other_chain = E.chain(other)
        if same_sound(track, chain, other, other_chain) then
          original, original_chain = other, other_chain
        end
      end
    end
    if not original then
      return
    end
    local new_guids = {}
    for i, plugin in ipairs(chain) do
      new_guids[original_chain[i].guid] = plugin.guid
    end
    local records = translate(E.read_text(note_of(original, text)), new_guids)
    if #records > 0 then
      E.write_records(track, records, chain, true)
    end
  end

  local function same_order(plugins, others)
    if #plugins ~= #others then
      return false
    end
    for i = 1, #plugins do
      if plugins[i].guid ~= others[i].guid then
        return false
      end
    end
    return true
  end

  -- {GUID of a plug-in -> its track} for all tracks
  local function find_all_plugins(tracks)
    local track_of = {}
    for _, track in ipairs(tracks) do
      for guid in E.guids(track):gmatch("%S+") do
        track_of[guid] = track
      end
    end
    return track_of
  end

  -- a record goes along with its plug-in to another track
  local function give_record(track, record)
    local chain = E.chain(track)
    local records = E.records(track, chain)
    if E.record_of(records, record.guid) then
      return
    end
    local new = { table.unpack(records) }
    new[#new + 1] = record
    E.write_records(track, new, chain, true)
  end

  -- the first look at a project: which tracks it has, and which notes have lost their track in an
  -- earlier session
  local function meet_project(tracks)
    for _, track in ipairs(tracks) do
      watched.known[r.GetTrackGUID(track)] = true
    end
    for i = 0, 9999 do
      local ok, guid = r.EnumProjExtState(0, NOTES, i)
      if not ok then
        break
      end
      if not watched.known[guid:upper()] then
        watched.gone[#watched.gone + 1] = guid
      end
    end
  end

  -- Keeps the texts true while the user moves, copies and deletes: the order of the plug-ins, copies
  -- get a text of their own, a record goes along with its plug-in to another track (it stays in the
  -- old text as well, that one counts again after Undo). Only in notes, because nothing changes for
  -- the user. The panel calls it all the time, it works when the project has changed.
  -- A project without a change is never touched, so opening writes nothing
  function E.watch()
    local project, changes = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
    if watched.project == project and watched.changes == changes then
      return
    end
    local is_new = watched.project ~= project
    if is_new then
      -- known: GUIDs of the tracks that were there before, seen: GUID of a track -> its plug-ins
      -- and text when it was looked at, gone: GUIDs of notes without a track
      watched = { project = project, known = {}, seen = {}, gone = {} }
    end
    watched.changes = changes
    if not is_new and r.IsProjectDirty(0) == 0 then
      return
    end
    local tracks = all_tracks()
    if is_new then
      meet_project(tracks)
      return
    end
    for _, track in ipairs(tracks) do
      local guid = r.GetTrackGUID(track)
      if not watched.known[guid] and not Plugins.frozen(track) then
        watched.known[guid] = true
        adopt_note(track, tracks)
      end
    end

    local track_of_plugin -- made when it is needed for the first time
    for _, track in ipairs(tracks) do
      local text = own_text(track)
      if text ~= "" and not Plugins.frozen(track) then
        local track_guid, guids = r.GetTrackGUID(track), E.guids(track)
        if watched.seen[track_guid] ~= guids .. text then
          local chain = E.chain(track)
          local records = E.records(track, chain)
          for _, record in ipairs(records) do
            if not guids:find(record.guid, 1, true) then
              track_of_plugin = track_of_plugin or find_all_plugins(tracks)
              local new_track = track_of_plugin[record.guid]
              if new_track and new_track ~= track and not Plugins.frozen(new_track) then
                give_record(new_track, record)
              end
            end
          end
          if records.copy or not same_order(records.seq, chain) then
            E.write_records(track, records, chain, true)
          end
          watched.seen[track_guid] = guids .. own_text(track)
        end
      end
    end
  end
end
