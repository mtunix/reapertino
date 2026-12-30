-- The plug-ins of a channel strip: the slots of effects, MIDI effects and the instrument with their
-- menu, moving them with the mouse, the field of the equalizer, the gain reduction, and the menu of
-- channel strip settings. Where they stand is decided in reapertino_inspector_strip.lua.
--
-- A plug-in is known by its track and its index there, as in REAPER's TrackFX functions.
local r = reaper
local max = math.max

return function(inspector)
  local U, common, eq = inspector.U, inspector.common, inspector.eq
  local plugins = inspector.plugins
  local COLOR, mouse, px = U.c, U.mouse, U.px
  local SLOT, ROUND = common.SLOT, common.ROUND
  local can_change_plugins = common.can_change_plugins
  local slots = {}

  -- values for TrackFX_Show
  local SHOW_IN_CHAIN, HIDE_WINDOW, SHOW_WINDOW = 1, 2, 3
  -- for MB
  local MB_OK, MB_YES_NO, ANSWER_YES = 0, 4, 6

  -- ---------------- Adding and opening plug-ins ----------------
  -- One undo step that moves or removes plug-ins: an Analyzer goes with its ReaEQ in the same step.
  -- fn: as for U.change
  local function change_order(undo, fn)
    U.change(undo, function()
      local result = fn()
      plugins.analyzer.settle()
      return result
    end)
  end

  local function toggle_window(track, index)
    local is_open = r.TrackFX_GetFloatingWindow(track, index)
    r.TrackFX_Show(track, index, is_open and HIDE_WINDOW or SHOW_WINDOW)
  end

  -- Adds a plug-in at this place, or at the end when place is nil. Returns its index, nil when REAPER
  -- cannot load it.
  local function add_plugin(track, name, place)
    local index = r.TrackFX_AddByName(track, name, false, -1)
    if index < 0 then
      return nil
    end
    if place and place < index then
      r.TrackFX_CopyToTrack(track, index, track, place, true)
      return place
    end
    return index
  end

  -- What a menu of plug-ins calls with the chosen one: inserts it at this place and opens it.
  local function inserter(track, place)
    return function(plugin)
      if not can_change_plugins(track) then
        return
      end
      U.change("Insert " .. plugin.short, function()
        local index = add_plugin(track, plugin.name, place)
        if not index then
          return false
        end
        r.TrackFX_Show(track, index, SHOW_WINDOW)
      end)
    end
  end

  -- the same, in the place of another plug-in
  local function replacer(track, index)
    return function(plugin)
      if not can_change_plugins(track) then
        return
      end
      change_order("Change plug-in to " .. plugin.short, function()
        if not add_plugin(track, plugin.name, index) then
          return false
        end
        r.TrackFX_Delete(track, index + 1)
        r.TrackFX_Show(track, index, SHOW_WINDOW)
      end)
    end
  end

  -- the entries of a menu with all instruments
  function slots.instrument_menu(track)
    return plugins.menu(true, inserter(track, 0))
  end

  local function midi_effect_menu(pick)
    local effects, jsfx = {}, {}
    for _, plugin in ipairs(plugins.all()) do
      if plugin.category == "MIDI" and not plugin.instrument then
        table.insert(plugin.kind == "JS" and jsfx or effects, {
          plugin.short,
          function()
            pick(plugin)
          end,
        })
      end
    end
    if #effects == 0 then
      effects = jsfx
    elseif #jsfx > 0 then
      effects[#effects + 1] = { "-" }
      effects[#effects + 1] = { "REAPER JSFX", sub = jsfx }
    end
    if #effects == 0 then
      return { { "No MIDI effects found", off = true } }
    end
    return effects
  end

  function slots.open_effect_menu(track, x, y)
    U.menu(plugins.menu(false, inserter(track)), x, y)
  end

  -- place: behind the MIDI effects that are there, so in front of the instrument
  function slots.open_midi_effect_menu(track, place, x, y)
    U.menu(midi_effect_menu(inserter(track, place)), x, y)
  end

  -- ---------------- The menu of a slot ----------------
  local function toggle_bypass(track, index)
    U.change("Bypass plug-in on/off", function()
      r.TrackFX_SetEnabled(track, index, not r.TrackFX_GetEnabled(track, index))
    end)
  end

  -- the entries, and the name of the preset that is chosen now
  local function preset_menu(track, index)
    local _, count = r.TrackFX_GetPresetIndex(track, index)
    if count == 0 then
      return { { "No presets", off = true } }, ""
    end
    local function step(undo, by)
      return function()
        U.change(undo, function()
          r.TrackFX_NavigatePresets(track, index, by)
        end)
      end
    end
    local _, name = r.TrackFX_GetPreset(track, index, "")
    local menu = {
      { "Next", step("Next preset", 1) },
      { "Previous", step("Previous preset", -1) },
    }
    return menu, name or ""
  end

  local function rename_plugin(track, index)
    local _, old = r.TrackFX_GetNamedConfigParm(track, index, "renamed_name")
    if not old or old == "" then
      old = plugins.slot_name(track, index)
    end
    local ok, new = r.GetUserInputs("Rename Plug-in", 1, "Name:,extrawidth=120,separator=\n", old)
    if ok then
      U.change("Rename plug-in", function()
        r.TrackFX_SetNamedConfigParm(track, index, "renamed_name", new)
      end)
    end
  end

  local function remove_plugin(track, index)
    if can_change_plugins(track) then
      change_order("Remove plug-in", function()
        r.TrackFX_Delete(track, index)
      end)
    end
  end

  local function open_slot_menu(track, index, is_instrument)
    local is_enabled = r.TrackFX_GetEnabled(track, index)
    local is_offline = r.TrackFX_GetOffline(track, index)
    local presets, preset = preset_menu(track, index)
    U.menu({
      {
        "No Plug-in",
        function()
          remove_plugin(track, index)
        end,
      },
      { "-" },
      { "Change To", sub = plugins.menu(is_instrument, replacer(track, index)) },
      { "-" },
      {
        "Bypass",
        function()
          toggle_bypass(track, index)
        end,
        on = not is_enabled,
      },
      {
        "Offline",
        function()
          U.change("Plug-in offline on/off", function()
            r.TrackFX_SetOffline(track, index, not is_offline)
          end)
        end,
        on = is_offline,
      },
      { "-" },
      { preset ~= "" and "Preset: " .. preset or "Preset", sub = presets },
      {
        "Rename…",
        function()
          rename_plugin(track, index)
        end,
      },
      {
        "Show in FX Window",
        function()
          r.TrackFX_Show(track, index, SHOW_IN_CHAIN)
        end,
      },
    })
  end

  -- ---------------- Moving plug-ins with the mouse ----------------
  -- The plug-in on its way: {track, index, name, width, color, target}
  local carried
  -- where it can be dropped, all slots of this drawing: {track, index, x, y, w, h}
  local targets = {}

  -- at the start of each drawing
  function slots.begin()
    targets = {}
  end

  function slots.add_target(track, index, x, y, w, h)
    targets[#targets + 1] = { track = track, index = index, x = x, y = y, w = w, h = h }
  end

  -- a bit larger than the slot, so that there is no gap between two of them
  local function target_under_mouse()
    local side, gap = px(8), px(1)
    local found
    for _, slot in ipairs(targets) do
      if
        mouse.x >= slot.x - side
        and mouse.x < slot.x + slot.w + side
        and mouse.y >= slot.y - gap
        and mouse.y <= slot.y + slot.h + gap
      then
        found = slot
      end
    end
    return found
  end

  -- a line where the plug-in would land, and its name under the mouse
  local function draw_carried()
    local plugin, target = carried, carried.target
    if target then
      local y = target.y - px(2)
      if target.track == plugin.track and target.index > plugin.index then
        y = target.y + target.h
      end
      U.rect(target.x, y, target.w, px(2), COLOR.text)
    end
    local x, y = mouse.x - plugin.width // 2, mouse.y - px(9)
    U.box(x, y, plugin.width, px(SLOT), px(4), plugin.color, 0.8)
    local text = plugin.name .. (mouse.alt and "  +" or "")
    U.text(text, x + px(5), y, plugin.width - px(10), px(SLOT), 11, COLOR.button_text, "c")
  end

  local function drop(plugin, target)
    local copy = mouse.alt
    local same_track = plugin.track == target.track
    if same_track and plugin.index == target.index and not copy then
      return
    end
    if not can_change_plugins(target.track) then
      return
    end
    if not copy and not can_change_plugins(plugin.track) then
      return
    end
    local Analyzer = plugins.analyzer
    local copies_analyzer = copy and Analyzer.of(plugin.track, plugin.index)
    change_order(copy and "Copy plug-in" or "Move plug-in", function()
      local place = target.index
      -- the free slot behind the last plug-in: there is one less while it moves
      local count = r.TrackFX_GetCount(target.track)
      if same_track and not copy and place >= count then
        place = count - 1
      end
      r.TrackFX_CopyToTrack(plugin.track, plugin.index, target.track, place, not copy)
      if copies_analyzer and not Analyzer.why_not(target.track, place) then
        Analyzer.switch_on(target.track, place)
      end
    end)
  end

  -- at the end of each drawing, when all targets are known
  function slots.update_carried()
    if not carried then
      U.over = nil
      return
    end
    U.dirty = true
    if mouse.held and not mouse.released then
      carried.target = target_under_mouse()
      U.over = draw_carried -- the toolkit calls it after everything else
      return
    end
    local plugin, target = carried, carried.target
    carried, U.over = nil, nil
    if target and common.track_exists(plugin.track) and common.track_exists(target.track) then
      drop(plugin, target)
    end
  end

  -- ---------------- A slot with a plug-in ----------------
  -- While the mouse is on it the power button appears in front of the name and the arrows of the menu
  -- behind it, as in Logic.
  local END_ZONE = 16 -- width of these two

  local function draw_slot_buttons(id, name, state, x, y, width, height)
    local zone = px(END_ZONE)
    U.tip(
      id,
      name
        .. state
        .. "\nClick: open. Left button: bypass. Arrows: menu. Drag: move, with Alt: copy"
    )
    U.icon("power", x, y, zone, height, mouse.x < x + zone and 1 or 0.6)
    local right = x + width - zone
    U.icon("updown", right, y, zone, height, mouse.x >= right and 1 or 0.6)
    U.text(name, x + zone, y, width - 2 * zone, height, 11, COLOR.button_text, "c")
  end

  function slots.plugin(id, track, index, x, y, width, color)
    local height = px(SLOT)
    local is_offline = r.TrackFX_GetOffline(track, index)
    local is_on = r.TrackFX_GetEnabled(track, index) and not is_offline
    local name = plugins.slot_name(track, index)
    local hit = U.hit(id, x, y, width, height)
    if not is_on then
      color = COLOR.button
    end
    U.box(x, y, width, height, px(ROUND), color)
    if hit.over then
      U.box(x, y, width, height, px(ROUND), COLOR.hover, 0.10)
    end
    if hit.over and not carried then
      local state = ""
      if is_offline then
        state = " (offline)"
      elseif not is_on then
        state = " (bypassed)"
      end
      draw_slot_buttons(id, name, state, x, y, width, height)
    else
      local ink = is_on and COLOR.button_text or COLOR.dim
      U.text(name, x + 1, y, width - 2, height, 11, ink, "c")
    end
    slots.add_target(track, index, x, y, width, height)

    if hit.held and hit.moved and not carried then
      carried = { track = track, index = index, name = name, width = width, color = color }
    end
    local function open_menu()
      mouse.held = nil
      open_slot_menu(track, index, r.TrackFX_GetInstrument(track) == index)
    end
    if hit.right then
      open_menu()
    elseif hit.click then
      local pressed_x = mouse.sx
      if pressed_x >= x + width - px(END_ZONE) then
        open_menu()
      elseif pressed_x < x + px(END_ZONE) or mouse.alt then
        toggle_bypass(track, index)
      else
        toggle_window(track, index)
      end
    end
  end

  -- ---------------- Equalizer ----------------
  local function insert_eq(track)
    if not can_change_plugins(track) then
      return
    end
    U.change("Insert EQ", function()
      local behind_instrument = r.TrackFX_GetInstrument(track) + 1
      local index = add_plugin(track, "ReaEQ (Cockos)", behind_instrument)
      if not index then
        return false
      end
      r.TrackFX_Show(track, index, SHOW_WINDOW)
    end)
  end

  function slots.eq(id, track, x, y, width, height)
    local tip = "Equalizer: click to open, on an empty box to insert ReaEQ"
    local hit = U.hit(id, x, y, width, height, tip)
    local index = eq.find(track)
    U.box(x, y, width, height, px(ROUND), index and COLOR.number_field or COLOR.empty)
    if hit.over then
      U.box(x, y, width, height, px(ROUND), COLOR.hover, 0.06)
    end
    if not index then
      U.text("EQ", x, y, width, height, 11, hit.over and COLOR.dim or COLOR.empty_text, "c")
      if hit.click then
        insert_eq(track)
      end
      return
    end
    eq.draw(track, index, x, y, width, height)
    if hit.click then
      toggle_window(track, index)
    end
    if hit.right then
      open_slot_menu(track, index, false)
    end
  end

  -- ---------------- Gain reduction ----------------
  local function gain_reduction(track, index)
    local ok, text = r.TrackFX_GetNamedConfigParm(track, index, "GainReduction_dB")
    if not ok then
      return nil
    end
    return math.abs(tonumber(text) or 0)
  end

  -- the plug-ins that are on and tell how much they turn down
  local function compressors_of(track)
    local compressors = {}
    for i = 0, r.TrackFX_GetCount(track) - 1 do
      if
        r.TrackFX_GetEnabled(track, i)
        and not r.TrackFX_GetOffline(track, i)
        and gain_reduction(track, i)
      then
        compressors[#compressors + 1] = i
      end
    end
    return compressors
  end

  -- top: rows above it are covered by the settings
  function slots.gain_reduction(id, track, x, y, width, height, top)
    local compressors = compressors_of(track)
    local tip = "Gain reduction: no compressor on this strip"
    if #compressors > 0 then
      tip = "Gain reduction: click to open the compressor"
    end
    local hit = U.hit(id .. "_gain", x, y, width, height, tip)
    U.box(x, y, width, height, px(3), #compressors > 0 and COLOR.number_field or COLOR.empty)
    if #compressors == 0 then
      return
    end
    -- the toolkit reads the meter at every step, also between two drawings
    local function read()
      if not common.track_exists(track) then
        return 0
      end
      local most = 0
      for _, index in ipairs(compressors) do
        most = max(most, gain_reduction(track, index) or 0)
      end
      return most
    end
    local rim = px(2)
    U.reduction(id .. "_reduction", x + rim, y + rim, width - px(4), px(4), read, top)
    if hit.click then
      toggle_window(track, compressors[1])
    end
  end

  -- ---------------- Channel strip settings ----------------
  -- They are FX chains of REAPER, see reapertino_plugins.lua. The name of the setting that was loaded
  -- or saved last is kept in the track.
  local SETTING_KEY = "P_EXT:reapertino_setting"
  local SAVE_TITLE = "Save Channel Strip Setting"

  function slots.setting_name(track)
    local _, name = r.GetSetMediaTrackInfo_String(track, SETTING_KEY, "", false)
    return name
  end

  -- how: see plugins.load
  local function load_setting(track, setting, how)
    if not can_change_plugins(track) then
      return
    end
    local loaded
    U.change("Channel strip setting " .. setting.name, function()
      loaded = plugins.load(track, setting.file, how)
      return loaded
    end)
    if not loaded then
      local message = "REAPER cannot read this setting:\n" .. setting.file
      r.MB(message, "Channel Strip Setting", MB_OK)
    end
  end

  -- asks for a name until there is one that may be used
  local function save_setting(track)
    local name = slots.setting_name(track)
    if name == "" then
      name = common.track_name(track)
    end
    while true do
      local ok
      ok, name = r.GetUserInputs(SAVE_TITLE, 1, "Name:,extrawidth=160,separator=\n", name)
      if not ok then
        return
      end
      local file = plugins.valid(name)
      local may_write = not file or not plugins.exists(file)
      if not may_write then
        local question = '"' .. file .. '" exists already. Replace it?'
        may_write = r.MB(question, SAVE_TITLE, MB_YES_NO) == ANSWER_YES
      end
      if may_write then
        local saved, why_not = plugins.save(track, name)
        if not saved then
          r.MB(why_not or "", SAVE_TITLE, MB_OK)
        end
        r.Undo_OnStateChangeEx2(0, "ReaPertino: Save channel strip setting", 1, -1)
        return
      end
      name = file
    end
  end

  local function reset_strip(track)
    if not can_change_plugins(track) then
      return
    end
    U.change("Reset channel strip", function()
      for i = r.TrackFX_GetCount(track) - 1, 0, -1 do
        r.TrackFX_Delete(track, i)
      end
      if track ~= r.GetMasterTrack(0) then
        for i = r.GetTrackNumSends(track, 0) - 1, 0, -1 do
          r.RemoveTrackSend(track, 0, i)
        end
      end
      r.SetMediaTrackInfo_Value(track, "D_VOL", 1)
      r.SetMediaTrackInfo_Value(track, "D_PAN", 0)
      r.GetSetMediaTrackInfo_String(track, SETTING_KEY, "", true)
    end)
  end

  -- the files, with a menu inside for each folder. how: see plugins.load
  local function setting_entries(track, settings, how)
    local entries = {}
    for i, setting in ipairs(settings) do
      if setting.sub then
        entries[i] = { setting.name, sub = setting_entries(track, setting.sub, how) }
      else
        entries[i] = {
          setting.name,
          function()
            load_setting(track, setting, how)
          end,
        }
      end
    end
    return entries
  end

  function slots.open_setting_menu(track, x, y)
    local settings = plugins.settings()
    local menu = setting_entries(track, settings)
    if #menu == 0 then
      menu[1] = { "No settings saved yet", off = true }
    else
      menu[#menu + 1] = { "-" }
      menu[#menu + 1] = { "Load Audio FX Only", sub = setting_entries(track, settings, "effects") }
      menu[#menu + 1] = { "Replace Everything", sub = setting_entries(track, settings, "all") }
    end
    menu[#menu + 1] = { "-" }
    menu[#menu + 1] = {
      "Save Channel Strip Setting as…",
      function()
        save_setting(track)
      end,
      off = r.TrackFX_GetCount(track) == 0,
    }
    menu[#menu + 1] = {
      "Reset Channel Strip",
      function()
        reset_strip(track)
      end,
    }
    U.menu(menu, x, y)
  end

  return slots
end
