-- The track part of the inspector: colour, icon, input, MIDI channel, delay and monitoring of the
-- selected track. A change goes to all selected tracks. The lines themselves are drawn by
-- reapertino_inspector_settings.lua.
local r = reaper
local floor = math.floor

return function(inspector)
  local U, common, settings = inspector.U, inspector.common, inspector.settings
  local core, icons = inspector.core, inspector.icons
  local COLOR, mouse, px = U.c, U.mouse, U.px
  local DARK = U.look.variant == "dark13"
  local change_each, selected_with = common.change_each, common.selected_with
  local track_integer = common.track_integer
  local INPUT_MIDI, INPUT_MIDI_CHANNEL = common.INPUT_MIDI, common.INPUT_MIDI_CHANNEL

  local function own_color(track)
    return common.color_of(track_integer(track, "I_CUSTOMCOLOR"))
  end

  -- ---------------- Colour and icon ----------------
  local function color_row(track)
    local function pick(native)
      change_each("Track color", selected_with(track), function(each_track)
        r.SetMediaTrackInfo_Value(each_track, "I_CUSTOMCOLOR", native)
      end)
    end
    return {
      height = settings.TALL,
      draw = function()
        settings.color("track_color", "Color", own_color(track), pick)
      end,
    }
  end

  -- the name of the icon: chosen by hand, else found by the track name when that is switched on, else
  -- the sound wave
  local function icon_of(track)
    local icon = icons.hand(track)
    if icon == "" then
      icon = icons.on() and icons.by_name(track)
    end
    if not icon or icon == "none" then
      return "wave"
    end
    return icon
  end

  -- Draws the icon as the track list shows it: lines in the track colour, only the sound wave stands
  -- on a tile.
  local function draw_icon(track, icon, right, y, height, is_over)
    local GREY = { 128, 134, 140 }
    local color = own_color(track)
    local ink = U.track_ink(color or GREY)
    if is_over then
      for i = 1, 3 do
        ink[i] = ink[i] + (255 - ink[i]) * 0.3
      end
    end
    local picture = icon == "wave" and "s_wave" or "g_" .. icon
    local picture_width, picture_height = U.size(picture)
    local x = right - picture_width
    local top = y + (height - 1 - picture_height) // 2
    if icon == "wave" then
      U.box(x, top, picture_width, picture_height, px(4), color or ink)
      U.image(picture, x, top)
    else
      U.tinted(picture, x + px(2), top, ink, settings.row_color())
    end
  end

  local function icon_row(track)
    local function draw(y, height)
      local icon = icon_of(track)
      local x, right = settings.draw_label("Icon")
      local width = U.size("s_" .. icon)
      if not DARK then
        right = x + width
      end
      local hit_x, hit_width = right - width - px(4), width + px(8)
      local hit = U.hit("track_icon", hit_x, y, hit_width, height, "Choose another icon")
      draw_icon(track, icon, right, y, height, hit.over)
      if hit.press then
        mouse.held = nil
        if not r.IsTrackSelected(track) then
          r.SetOnlyTrackSelected(track)
        end
        core.icons("choose")
        U.dirty = true
      end
    end
    return { draw = draw, height = settings.TALL }
  end

  -- ---------------- Input, MIDI channel, monitoring ----------------
  local function input_row(track)
    local function draw()
      local name, is_midi = common.input_name(track)
      local label = "Input"
      if is_midi then
        label = "MIDI Input"
        name = name:gsub("^All MIDI$", "All")
      end
      settings.choice("track_input", label, name, function(x, y)
        common.open_input_menu(track, x, y)
      end, "What this track records")
    end
    return { draw = draw }
  end

  local function channel_name(channel)
    return channel == 0 and "All" or tostring(channel)
  end

  local function set_midi_channel(track, channel)
    change_each("MIDI input channel", selected_with(track), function(each_track)
      local input = track_integer(each_track, "I_RECINPUT")
      if input < 0 or input & INPUT_MIDI == 0 then
        return false
      end
      r.SetMediaTrackInfo_Value(each_track, "I_RECINPUT", input & ~INPUT_MIDI_CHANNEL | channel)
    end)
  end

  local function midi_channel_row(track)
    -- read before any line is drawn: the menu of the line above may choose an audio input, and this
    -- line is still drawn once more after that
    local _, now = common.midi_input(track_integer(track, "I_RECINPUT"))
    local function draw()
      settings.choice("track_channel", "MIDI In Channel", channel_name(now), function(x, y)
        local menu = {}
        for channel = 0, 16 do
          menu[#menu + 1] = {
            channel_name(channel),
            function()
              set_midi_channel(track, channel)
            end,
            on = now == channel,
          }
        end
        U.menu(menu, x, y)
      end)
    end
    return { draw = draw }
  end

  -- the values of I_RECMON: 0, 1 and 2
  local MONITORING = { [0] = "Off", "On", "Auto" }
  local MONITORING_MENU = { [0] = "Off", "On", "Auto (not while playing)" }

  local function monitoring_row(track)
    local function draw()
      local now = track_integer(track, "I_RECMON")
      settings.choice("track_monitor", "Input Monitoring", MONITORING[now] or "On", function(x, y)
        local menu = {}
        for mode = 0, #MONITORING_MENU do
          menu[#menu + 1] = {
            MONITORING_MENU[mode],
            function()
              change_each("Input monitoring", selected_with(track), function(each_track)
                r.SetMediaTrackInfo_Value(each_track, "I_RECMON", mode)
              end)
            end,
            on = now == mode,
          }
        end
        U.menu(menu, x, y)
      end, "Hear the input")
    end
    return { draw = draw }
  end

  -- ---------------- Delay ----------------
  -- the flags in I_PLAY_OFFSET_FLAG
  local OFFSET_OFF, OFFSET_IN_SAMPLES = 1, 2

  local function sample_rate()
    if r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 0, false) == 1 then
      return r.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false)
    end
    local ok, rate = r.GetAudioDeviceInfo("SRATE", "")
    return ok and tonumber(rate) or 44100
  end

  local function delay_row(track)
    local field = {
      things = selected_with(track),
      pointer_type = "MediaTrack*",
      undo = "Track delay",
      tip = "Plays the whole track later or earlier",
      to_text = common.decimals("%.1f"),
      unit = "ms",
      step = 0.5,
      round = 0.1,
      low = -500,
      high = 500,
      normal = 0,
      get = function(each_track)
        local flags = track_integer(each_track, "I_PLAY_OFFSET_FLAG")
        if flags & OFFSET_OFF ~= 0 then
          return 0
        end
        local offset = common.track_value(each_track, "D_PLAY_OFFSET")
        local per_second = flags & OFFSET_IN_SAMPLES ~= 0 and sample_rate() or 1
        return offset * 1000 / per_second
      end,
      set = function(each_track, value)
        local flags = value == 0 and OFFSET_OFF or 0
        r.SetMediaTrackInfo_Value(each_track, "I_PLAY_OFFSET_FLAG", flags)
        r.SetMediaTrackInfo_Value(each_track, "D_PLAY_OFFSET", value / 1000)
      end,
    }
    return {
      draw = function()
        settings.number("track_delay", "Delay", field)
      end,
    }
  end

  -- ---------------- The section ----------------
  local function groups_of(track)
    if track == r.GetMasterTrack(0) then
      return { { id = "general", name = "General", open = true, rows = { color_row(track) } } }
    end
    local general = { icon_row(track), input_row(track) }
    local extra = { monitoring_row(track) }
    if DARK then
      table.insert(general, 1, color_row(track))
    else
      extra[2] = color_row(track)
    end
    local _, is_midi = common.input_name(track)
    if is_midi then
      general[#general + 1] = midi_channel_row(track)
    end
    general[#general + 1] = delay_row(track)
    return {
      { id = "general", name = "General", open = true, rows = general },
      { id = "extra", name = "More", rows = extra, hidden = true },
    }
  end

  local track_part = {}

  -- track: the selected track, or nil
  function track_part.draw(track)
    local name, rename = "No Track Selected", nil
    if track then
      name = common.track_name(track)
      if track ~= r.GetMasterTrack(0) then
        rename = function()
          common.rename_track(track, "name_track")
        end
      end
    end
    settings.heading("track", "Track:", name, settings.is_open("track"), rename)
    -- a click on the heading may have changed it just now
    if not settings.is_open("track") then
      return
    end
    if track then
      settings.section("track", groups_of(track))
    else
      settings.message("Select a track to see its settings") -- the same words as in the library
    end
  end

  return track_part
end
