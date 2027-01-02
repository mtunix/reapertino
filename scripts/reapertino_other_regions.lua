-- Show Other Regions: the piano roll shows the other MIDI regions of the track faded, and only the
-- active one can be edited. This file does the work for the command (L.midi_other_regions in
-- reapertino_core_notes.lua) and for the helper (reapertino_control_bar_state.lua), which looks
-- several times a second whether the piano roll still shows the right regions.
--
-- REAPER can do all of it, but only while it opens a region: new regions and those of another track
-- come late or not at all, and each action that adds regions (40799 "Display all MIDI media items
-- on this track" and its neighbours) makes them editable. So the active region is opened again,
-- with the settings that this file needs, and everything that REAPER moves by that is put back: the
-- view, the selection, the keyboard focus. That is no undo step and no change of the project.
--
-- The settings are changed in memory only, reaper.ini keeps those of the user: so an uninstallation
-- finds them there. The helper sets ours at each start of REAPER.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local hidden_regions = dofile(HERE .. "reapertino_hidden_regions.lua")
dofile(HERE .. "reapertino_compat.lua")

local Other = {}

-- The switch, kept with REAPER's settings: "" is off, else the user's own values of the bits that
-- are changed: "<those of midieditor> <those of midivu>"
local SAVED, SWITCH = "ReaPertino", "other_regions"

-- The bits of REAPER's setting "midieditor" (Preferences > MIDI Editor) that are changed
local OPENS_ALL_OF_TRACK = 0x10 -- opening a region opens all of its track; without it: the selected
local EDITABILITY_NOT_LINKED = 0x200 -- without it the active region is the only one to be edited
local VISIBILITY_NOT_LINKED = 0x400 -- without it the active region is the only one to be seen
local ONLY_LANES_THAT_PLAY = 0x4000 -- without it inactive track alternatives would be seen too
local EDITOR_BITS = OPENS_ALL_OF_TRACK
  | EDITABILITY_NOT_LINKED
  | VISIBILITY_NOT_LINKED
  | ONLY_LANES_THAT_PLAY
local EDITOR_WITH_OTHERS = OPENS_ALL_OF_TRACK | VISIBILITY_NOT_LINKED | ONLY_LANES_THAT_PLAY
local EDITOR_WITH_ONE = EDITABILITY_NOT_LINKED -- as installer/preferences.py sets it
-- without it the region that is selected in the arrange window becomes the active one
local DOES_NOT_FOLLOW_SELECTION = 0x80
-- "Opacity of inactive secondary items" has four bits of the setting "midivu": 0 is 25 %, and each
-- step 6.25 % more
local OPACITY_BITS = 0xF << 24
local OPACITY_40_PERCENT = 2 << 24

local ACTION_OPEN_IN_MIDI_EDITOR = 40153
local SECTION_MIDI_EDITOR = 32060
local EDITOR_CLOSE = 2
local EDITOR_PIANO_ROLL_MODE = 40042
local EDITOR_DRUM_MODE = 40043
local EDITOR_TIED_TO_ARRANGE = 40640
local EDITOR_ZOOM_TO_LOOP = 40726
local EDITOR_LINK_VISIBILITY = 40892
local EDITOR_SCORE_MODE = 40954

-- ---------------- The switch ----------------

-- where set_config_var_string writes to
local IN_MEMORY, IN_FILE_TOO = 0, 1

-- The bits of "midieditor" that Other.hold_score has turned on for a while. All scripts see them
local LIVE, HELD = "ReaPertinoLive", "ScoreIsHeld"

local function held_bits()
  return math.tointeger(tonumber(r.GetExtState(LIVE, HELD))) or 0
end

local function read_setting(name)
  local _, value = r.get_config_var_string(name)
  return math.tointeger(tonumber(value)) or 0
end

-- ... without the bits that are held: nobody else has to know about them
local function get_setting(name)
  local value = read_setting(name)
  return name == "midieditor" and value & ~held_bits() or value
end

-- All other bits belong to the user and stay. What is held is never written into the file, and never
-- missing in memory: REAPER would end at once. false when REAPER cannot do that
local function set_bits(name, mask, bits, where)
  local value = get_setting(name) & ~mask | bits
  local held = name == "midieditor" and held_bits() or 0
  if where == IN_FILE_TOO and held ~= 0 then
    r.set_config_var_string(name, tostring(value), IN_FILE_TOO)
    where = IN_MEMORY
  end
  return r.set_config_var_string(name, tostring(value | held), where) ~= 0
end

function Other.is_on()
  return r.GetExtState(SAVED, SWITCH) ~= ""
end

local function set_own_settings()
  local editor_bits, opacity = r.GetExtState(SAVED, SWITCH):match("^(%d+) (%d+)$")
  editor_bits = math.tointeger(tonumber(editor_bits)) or EDITOR_WITH_ONE
  opacity = math.tointeger(tonumber(opacity)) or 0
  set_bits("midieditor", EDITOR_BITS, editor_bits & EDITOR_BITS, IN_FILE_TOO)
  set_bits("midivu", OPACITY_BITS, opacity & OPACITY_BITS, IN_FILE_TOO)
end

-- Sets what this file needs, at the start of REAPER too. The user's own settings first: when an
-- option of the piano roll is switched, REAPER writes the whole number into its file, also our bits
function Other.apply_settings()
  set_own_settings()
  set_bits("midivu", OPACITY_BITS, OPACITY_40_PERCENT, IN_MEMORY)
  return set_bits("midieditor", EDITOR_BITS, EDITOR_WITH_OTHERS, IN_MEMORY)
end

-- At the start of the helper. REAPER has the values of its file then, those of the user. He may have
-- changed them while ReaPertino was not there, so they count, and not what was noted when this was
-- switched on. When the helper is started anew they are ours already, and the note stays
function Other.start()
  local editor_bits, opacity = r.GetExtState(SAVED, SWITCH):match("^(%d+) (%d+)$")
  local present_bits = get_setting("midieditor") & EDITOR_BITS
  local present_opacity = get_setting("midivu") & OPACITY_BITS
  if present_bits ~= EDITOR_WITH_OTHERS then
    editor_bits = present_bits
  end
  if present_opacity ~= OPACITY_40_PERCENT then
    opacity = present_opacity
  end
  if editor_bits and opacity then
    r.SetExtState(SAVED, SWITCH, editor_bits .. " " .. opacity, true)
  end
  Other.apply_settings()
end

-- ---------------- The score of REAPER 7.18 ----------------

-- It ends when the score follows the selection to another region. By its list of changes 7.19 is
-- the first that does not
local ENDS_WHEN_SCORE_FOLLOWS = reapertino_compat.version < 7019
-- the second one, because without it the selected region would be seen and edited beside the active one
local SCORE_STAYS = DOES_NOT_FOLLOW_SELECTION | VISIBILITY_NOT_LINKED

-- the user's own "midieditor" when it was written last
local written_setting

-- There the score stays with its region, until another one is opened with a double click. For the
-- helper, in every round
function Other.hold_score()
  if not ENDS_WHEN_SCORE_FOLLOWS then
    return
  end
  local is_score = r.MIDIEditor_GetActive()
    and r.GetToggleCommandStateEx(SECTION_MIDI_EDITOR, EDITOR_SCORE_MODE) == 1
  local held = held_bits()
  local missing = is_score and SCORE_STAYS & ~read_setting("midieditor") or 0
  if missing ~= 0 then
    r.SetExtState(LIVE, HELD, tostring(held | missing), false)
  elseif held ~= 0 and not is_score then
    local own = get_setting("midieditor")
    r.DeleteExtState(LIVE, HELD, false)
    r.set_config_var_string("midieditor", tostring(own), IN_MEMORY)
  elseif held == 0 or get_setting("midieditor") == written_setting then
    return
  end
  -- when an option was switched in the score, REAPER has written what is held into its file as well
  if Other.is_on() then
    Other.apply_settings()
  else
    set_bits("midieditor", 0, 0, IN_FILE_TOO)
  end
  written_setting = get_setting("midieditor")
end

-- ---------------- Which regions ----------------

-- the takes of the editor as a set. editable: only those that can be edited. Also their number
local function shown_takes(editor, editable)
  local takes, count = {}, 0
  while true do
    local take = r.MIDIEditor_EnumTakes(editor, count, editable)
    if not take then
      return takes, count
    end
    takes[take] = true
    count = count + 1
  end
end

-- What was found last: with hundreds of regions it takes too long for every turn. No number tells
-- about every change, those of scripts count only after an undo step
local found = {}
local FOUND_IS_GOOD_FOR = 0.15 -- seconds

-- the takes that should be visible, with the active one, as a set and their number
local function takes_of_track(active_take)
  local now = r.time_precise()
  local track = r.GetMediaItemTake_Track(active_take)
  local item_count = r.CountTrackMediaItems(track)
  if
    found.active_take == active_take
    and found.item_count == item_count
    and now - found.at < FOUND_IS_GOOD_FOR
  then
    return found.takes, found.count
  end
  local takes, count = { [active_take] = true }, 1
  for i = 0, item_count - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local take = r.GetActiveTake(item)
    if take and not takes[take] and r.TakeIsMIDI(take) and hidden_regions.is_heard(item) then
      takes[take] = true
      count = count + 1
    end
  end
  found = {
    active_take = active_take,
    item_count = item_count,
    at = now,
    takes = takes,
    count = count,
  }
  return takes, count
end

local function is_same_set(a, count_of_a, b, count_of_b)
  if count_of_a ~= count_of_b then
    return false
  end
  for entry in pairs(a) do
    if not b[entry] then
      return false
    end
  end
  return true
end

-- ---------------- The view ----------------

-- The view is only in the state of the region, in the line CFGEDITVIEW of the take: the first place
-- on the left (ppq), pixels per ppq, [4] the height of a key in pixels. nil when it was never open
function Other.editor_view(take)
  local item = r.GetMediaItemTake_Item(take)
  local _, state = r.GetItemStateChunk(item, "", false)
  local takes_before = r.GetMediaItemTakeInfo_Value(take, "IP_TAKENUMBER")
  local line = ""
  for found in state:gmatch("\nCFGEDITVIEW ([^\n]+)") do
    line = found
    if takes_before == 0 then
      break
    end
    takes_before = takes_before - 1
  end
  local numbers = {}
  for word in line:gmatch("%S+") do
    numbers[#numbers + 1] = tonumber(word)
  end
  if not numbers[4] then
    return nil
  end
  return { left = numbers[1], pixels_per_ppq = numbers[2], key_height = numbers[4] }
end

-- Scrolls and zooms so that the view is as before. Only "Zoom to project loop selection" can reach
-- any place, so the locators stand there for a moment
local function restore_view(editor, take, view)
  local now = Other.editor_view(take)
  local function is_there()
    return math.abs(now.left - view.left) * view.pixels_per_ppq < 0.5
      and math.abs(now.pixels_per_ppq / view.pixels_per_ppq - 1) < 1e-4
  end
  if not now or view.pixels_per_ppq <= 0 or is_there() then
    return
  end

  local MARGIN = 0.03 -- REAPER leaves this part of the range free at each side
  local LIKELY_WIDTH = 1500 -- pixels, only for the first try
  local length = LIKELY_WIDTH / view.pixels_per_ppq
  local from = view.left + MARGIN * length
  local is_cycling = r.GetSetRepeat(-1) == 1
  local link_action = 40621 -- "Loop points linked to time selection"
  local is_linked = r.GetToggleCommandState(link_action) == 1
  -- first, so that the playhead does not jump into the range
  if is_cycling then
    r.GetSetRepeat(0)
  end
  if is_linked then
    r.Main_OnCommand(link_action, 0)
  end
  local old_from, old_to = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  -- The first try shows how wide the piano roll is and where its zero is, the second one fits. The
  -- others are for rounding
  for _ = 1, 4 do
    local from_time = r.MIDI_GetProjTimeFromPPQPos(take, from)
    local to_time = r.MIDI_GetProjTimeFromPPQPos(take, from + length)
    r.GetSet_LoopTimeRange2(0, true, true, from_time, to_time, false)
    r.MIDIEditor_OnCommand(editor, EDITOR_ZOOM_TO_LOOP)
    now = Other.editor_view(take)
    if is_there() then
      break
    end
    local new_length = length * now.pixels_per_ppq / view.pixels_per_ppq
    from = from + view.left - now.left + MARGIN * (new_length - length)
    length = new_length
  end
  r.GetSet_LoopTimeRange2(0, true, true, old_from, old_to, false)
  if is_linked then
    r.Main_OnCommand(link_action, 0)
  end
  if is_cycling then
    r.GetSetRepeat(1)
  end
end

-- ---------------- Opening again ----------------

-- Makes these items the only selected ones. Returns a function that brings the old selection back
local function select_only(items)
  local selected = {}
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    selected[#selected + 1] = r.GetSelectedMediaItem(0, i)
  end
  if #selected == 1 and #items == 1 and selected[1] == items[1] then
    return function() end
  end
  local function exchange(old, new)
    for _, item in ipairs(old) do
      r.SetMediaItemSelected(item, false)
    end
    for _, item in ipairs(new) do
      r.SetMediaItemSelected(item, true)
    end
  end
  exchange(selected, items)
  return function()
    exchange(items, selected)
  end
end

-- a function that gives the keys back to the window that has them now
local function hold_focus()
  if r.BR_Win32_SetFocus then
    local focused = r.BR_Win32_GetFocus()
    return function()
      if focused and r.BR_Win32_GetFocus() ~= focused then
        r.BR_Win32_SetFocus(focused)
      end
    end
  end
  local context = r.GetCursorContext()
  return function()
    if context >= 0 then
      r.SetCursorContext(context)
    end
  end
end

-- Takes all regions out of the editor but those of `takes`, a set with the active one. REAPER does
-- that at the moment when the visibility is linked: the active region and the selected ones stay
local function show_only(editor, takes)
  local settings = get_setting("midieditor") & EDITOR_BITS
  local items = {}
  for take in pairs(takes) do
    items[#items + 1] = r.GetMediaItemTake_Item(take)
  end
  r.PreventUIRefresh(1)
  local restore_selection = select_only(items)
  set_bits("midieditor", EDITOR_BITS, EDITOR_WITH_ONE | VISIBILITY_NOT_LINKED, IN_MEMORY)
  r.MIDIEditor_OnCommand(editor, EDITOR_LINK_VISIBILITY)
  -- that action has written the settings into the file
  if Other.is_on() then
    Other.apply_settings()
  else
    set_bits("midieditor", EDITOR_BITS, settings, IN_FILE_TOO)
  end
  restore_selection()
  r.PreventUIRefresh(-1)
end

-- REAPER before 7.23 does not know ONLY_LANES_THAT_PLAY and opens every region of the track
local function take_out_unheard(editor, heard)
  for take in pairs((shown_takes(editor, false))) do
    if not heard[take] then
      show_only(editor, heard)
      return
    end
  end
end

-- Opens the active region again, with the others of its track: `heard`, a set with the active one.
-- are_locked: no other region can be edited now. Those that can have to be taken out first, else
-- they stay as they are. This happens when the piano roll is opened with several selected regions
local function show_all_of_track(editor, take, heard, are_locked)
  local is_tied = r.GetToggleCommandStateEx(SECTION_MIDI_EDITOR, EDITOR_TIED_TO_ARRANGE) == 1
  local view = not is_tied and Other.editor_view(take)
  local arrange_from, arrange_to = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)

  r.PreventUIRefresh(1)
  local restore_focus = hold_focus()
  local restore_selection = select_only({ r.GetMediaItemTake_Item(take) })
  if not are_locked then
    show_only(editor, { [take] = true })
  end
  r.Main_OnCommand(ACTION_OPEN_IN_MIDI_EDITOR, 0)
  take_out_unheard(editor, heard)
  restore_selection()
  if view then
    restore_view(editor, take, view)
  end
  r.GetSet_ArrangeView2(0, true, 0, 0, arrange_from, arrange_to)
  restore_focus()
  r.PreventUIRefresh(-1)
end

local function is_visible(window)
  return not r.BR_Win32_IsWindowVisible or r.BR_Win32_IsWindowVisible(window)
end

local function a_mouse_button_is_down()
  local LEFT, RIGHT = 1, 2
  return r.BR_Win32_GetKeyState
    and (r.BR_Win32_GetKeyState(LEFT) & 0x8000 ~= 0 or r.BR_Win32_GetKeyState(RIGHT) & 0x8000 ~= 0)
end

local function is_recording()
  local RECORDING = 4
  return r.GetPlayState() & RECORDING ~= 0
end

-- in the score REAPER lets all visible regions be edited, so there the others are not shown
local function is_piano_roll()
  return r.GetToggleCommandStateEx(SECTION_MIDI_EDITOR, EDITOR_PIANO_ROLL_MODE) == 1
    or r.GetToggleCommandStateEx(SECTION_MIDI_EDITOR, EDITOR_DRUM_MODE) == 1
end

-- "midieditor" at the last look
local known_setting

-- What was tried last. When REAPER shows other regions than expected, the same is not tried again
-- and again
local last_try = {}

-- Shows the regions that belong into the piano roll now, if they are not there yet
function Other.refresh()
  -- An option or the preferences were changed: that may have unlocked the others
  if Other.is_on() and get_setting("midieditor") ~= known_setting then
    Other.apply_settings()
    known_setting = get_setting("midieditor")
  end
  local editor = r.MIDIEditor_GetActive()
  local take = editor and r.MIDIEditor_GetTake(editor)
  if not take or not r.ValidatePtr(take, "MediaItem_Take*") or not is_visible(editor) then
    return
  end
  local item = r.GetMediaItemTake_Item(take)
  -- opening the region would show its other take
  local shows_other_take = r.GetActiveTake(item) ~= take
  if shows_other_take or r.GetItemProjectContext(item) ~= r.EnumProjects(-1) then
    return
  end
  local with_others = Other.is_on() and is_piano_roll()
  local wanted, wanted_count = { [take] = true }, 1
  if with_others then
    wanted, wanted_count = takes_of_track(take)
  end
  local shown, shown_count = shown_takes(editor, false)
  local _, editable_count = shown_takes(editor, true)
  local are_locked = editable_count <= 1
  if are_locked and is_same_set(wanted, wanted_count, shown, shown_count) then
    last_try = {}
    return
  end
  if a_mouse_button_is_down() or is_recording() then
    return
  end
  local changes = r.GetProjectStateChangeCount(0)
  local is_known = last_try.take == take
    and last_try.changes == changes
    and last_try.wanted == wanted_count
  -- But others that can be edited are never left alone. With several selected regions REAPER may
  -- unlock them once more, a moment after they were locked here
  if is_known and are_locked then
    return
  end
  if with_others then
    -- what was found a moment ago may be gone: Undo puts other regions in the place of some
    found = {}
    wanted, wanted_count = takes_of_track(take)
    if are_locked and is_same_set(wanted, wanted_count, shown, shown_count) then
      last_try = {}
      return
    end
  end
  last_try = { take = take, changes = changes, wanted = wanted_count }
  if with_others then
    show_all_of_track(editor, take, wanted, are_locked)
  else
    show_only(editor, wanted)
  end
end

-- ---------------- Track alternatives ----------------

-- how far apart two regions are, in seconds. Below 0: so long they are heard together
local function distance(a, b)
  local a_from, b_from =
    r.GetMediaItemInfo_Value(a, "D_POSITION"), r.GetMediaItemInfo_Value(b, "D_POSITION")
  local a_to = a_from + r.GetMediaItemInfo_Value(a, "D_LENGTH")
  local b_to = b_from + r.GetMediaItemInfo_Value(b, "D_LENGTH")
  return math.max(a_from, b_from) - math.min(a_to, b_to), math.abs(a_from - b_from)
end

-- the MIDI region that is at the place of this hidden one now, else the nearest on its track. Also
-- whether they overlap
local function region_instead_of(item)
  local track = r.GetMediaItem_Track(item)
  local nearest, least, least_shift
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local other = r.GetTrackMediaItem(track, i)
    local take = r.GetActiveTake(other)
    if take and r.TakeIsMIDI(take) and hidden_regions.is_heard(other) then
      local apart, shift = distance(item, other)
      if not least or apart < least - 1e-6 or apart < least + 1e-6 and shift < least_shift then
        nearest, least, least_shift = other, apart, shift
      end
    end
  end
  return nearest, nearest and least < 0
end

-- the keys go to the arrange window when they were in the piano roll
local function close(editor)
  local window = r.BR_Win32_GetFocus and r.BR_Win32_GetFocus()
  while window and window ~= editor do
    window = r.BR_Win32_GetParent(window)
  end
  r.MIDIEditor_OnCommand(editor, EDITOR_CLOSE)
  if window then
    r.SetCursorContext(1, nil)
  end
end

local function open_instead(editor, take, item, overlaps)
  local new_take = r.GetActiveTake(item)
  local is_tied = r.GetToggleCommandStateEx(SECTION_MIDI_EDITOR, EDITOR_TIED_TO_ARRANGE) == 1
  local view = overlaps and not is_tied and Other.editor_view(take)
  if view then
    local left = r.MIDI_GetProjTimeFromPPQPos(take, view.left)
    view.left = r.MIDI_GetPPQPosFromProjTime(new_take, left)
  end
  local arrange_from, arrange_to = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)

  r.PreventUIRefresh(1)
  local restore_focus = hold_focus()
  local restore_selection = select_only({ item })
  r.Main_OnCommand(ACTION_OPEN_IN_MIDI_EDITOR, 0)
  restore_selection()
  if view then
    restore_view(editor, new_take, view)
  end
  r.GetSet_ArrangeView2(0, true, 0, 0, arrange_from, arrange_to)
  restore_focus()
  r.PreventUIRefresh(-1)
end

local function is_take_hidden(take)
  return r.ValidatePtr2(0, take, "MediaItem_Take*")
    and hidden_regions.is_hidden(r.GetMediaItemTake_Item(take))
end

-- The piano roll never stays on a region of a track alternative that is hidden: notes would go into
-- it, and nobody would hear or see them. It shows what the active alternative has there, and closes
-- when that has no MIDI region. No matter who switched, the helper calls this in every round. No
-- undo step
function Other.leave_hidden()
  local editor = r.MIDIEditor_GetActive()
  local take = editor and r.MIDIEditor_GetTake(editor)
  if not take or not is_take_hidden(take) or a_mouse_button_is_down() or is_recording() then
    return
  end
  local item, overlaps = region_instead_of(r.GetMediaItemTake_Item(take))
  if item then
    open_instead(editor, take, item, overlaps)
    editor = r.MIDIEditor_GetActive()
    take = editor and r.MIDIEditor_GetTake(editor)
    -- when several regions were open, REAPER keeps them beside the new one
    for other in pairs(take and shown_takes(editor, false) or {}) do
      if is_take_hidden(other) then
        show_only(editor, { [take] = true })
        break
      end
    end
  end
  if editor and take and is_take_hidden(take) then
    close(editor)
  end
end

-- ---------------- For the helper, and the command ----------------

-- Refreshes, for the helper, which calls this in every round. It waits the longer the more regions
-- there are: asking for each of 1000 regions 30 times a second takes 15 % of a processor core.
-- Never when another region has become the active one, then the others have to be locked at once
local PAUSE_FOR_EACH_REGION, LONGEST_PAUSE = 0.0005, 0.5 -- seconds
local next_look, looked_at_take = 0, nil

function Other.look()
  local editor = r.MIDIEditor_GetActive()
  local take = editor and r.MIDIEditor_GetTake(editor)
  local now = r.time_precise()
  if take == looked_at_take and now < next_look then
    return
  end
  looked_at_take = take
  Other.refresh()
  local count = found.active_take == take and found.count or 0
  next_look = now + math.min(LONGEST_PAUSE, count * PAUSE_FOR_EACH_REGION)
end

-- The command: on or off. false when this REAPER lets no script change its settings
function Other.switch()
  if Other.is_on() then
    set_own_settings()
    r.DeleteExtState(SAVED, SWITCH, true)
  else
    local editor_bits = get_setting("midieditor") & EDITOR_BITS
    local opacity = get_setting("midivu") & OPACITY_BITS
    r.SetExtState(SAVED, SWITCH, ("%d %d"):format(editor_bits, opacity), true)
    if not Other.apply_settings() then
      r.DeleteExtState(SAVED, SWITCH, true)
      return false
    end
  end
  last_try = {}
  Other.refresh()
  return true
end

return Other
