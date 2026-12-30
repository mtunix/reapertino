-- The channel strips in the lower part of the inspector: which parts a strip has, where they stand,
-- and its fader, meter, knob and buttons. Plug-ins are in reapertino_inspector_slots.lua, output,
-- sends and groups in reapertino_inspector_routing.lua.
--
-- The settings of region and track lie over the upper end of the strips, down to the row "top". Only
-- what is below that row is drawn and answers the mouse.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

local ACTION_UNSOLO_ALL = 40340 -- Track: Unsolo all tracks
local ACTION_RENDER = 40015 -- File: Render project to disk...
local ACTION_MASTER_MONO = 40917 -- Master track: Toggle stereo/mono (L+R)

return function(inspector)
  local U, common = inspector.U, inspector.common
  local slots, routing, plugins = inspector.slots, inspector.routing, inspector.plugins
  local COLOR, mouse, px = U.c, U.mouse, U.px
  local SLOT, ROUND = common.SLOT, common.ROUND
  local button = common.button
  local track_value, track_integer = common.track_value, common.track_integer
  local strips = {}

  -- ---------------- Places of the parts ----------------
  -- The upper edge of every part, in pixels at 100% counted from the lower edge of the panel. The
  -- places are Logic's.
  local WIDTH = 71 -- of the parts of a strip
  local NAME, MUTE, RECORD, FADER, VOLUME, PAN = 23, 52, 74, 221, 266, 310
  local AUTOMATION, GROUP, OUTPUT = 339, 365, 391
  local NAME_HEIGHT, PAN_HEIGHT, EQ_HEIGHT, GAIN_HEIGHT = 18, 36, 29, 8
  local FADER_WAY = 136 -- length of the fader and of the meter, from the top to the bottom of the scale
  -- from one slot of a list to the next
  strips.SLOT_STEP = 21
  local SLOT_STEP = strips.SLOT_STEP
  local LOW_SLOT = 9 -- a free slot when no other strip needs the room for a whole one

  local function has_midi(track)
    if track == r.GetMasterTrack(0) then
      return false
    end
    local _, is_midi = common.input_name(track)
    return is_midi
  end

  -- the numbers of the plug-ins in front of the instrument and behind it. An Analyzer has no slot, it
  -- is a switch of its ReaEQ
  local function plugins_around(track, instrument)
    local before, behind = {}, {}
    for _, index in ipairs(plugins.analyzer.plugins_of_user(track)) do
      if index < instrument then
        before[#before + 1] = index
      elseif index > instrument then
        behind[#behind + 1] = index
      end
    end
    return before, behind
  end

  -- What stands above the output depends on how many sends and plug-ins there are. The longest list
  -- of all tracks counts, so that the parts of both strips stand side by side.
  function strips.measure(tracks)
    local effects, sends, midi_effects, any_midi = 0, 0, 0, false
    for _, track in ipairs(tracks) do
      local instrument = r.TrackFX_GetInstrument(track) -- -1: none
      -- what stands in front of the instrument are MIDI effects
      local before, behind = plugins_around(track, instrument)
      midi_effects = max(midi_effects, #before)
      effects = max(effects, #behind)
      if track ~= r.GetMasterTrack(0) then
        sends = max(sends, r.GetTrackNumSends(track, 0))
      end
      any_midi = any_midi or instrument >= 0 or has_midi(track)
    end

    -- a list with the low slot below it
    local function list_height(count, low_slot)
      return count == 0 and SLOT or count * SLOT_STEP + low_slot
    end
    local places = { most_sends = sends }
    places.sends = 399 + list_height(sends, LOW_SLOT)
    places.effects_height = list_height(effects, 10)
    places.effects = places.sends + 9 + places.effects_height
    places.input = places.effects + 8 + SLOT
    places.midi_effects_height = list_height(midi_effects, LOW_SLOT)
    places.midi_effects = places.input
    if any_midi then
      places.midi_effects = places.input + 8 + places.midi_effects_height
    end
    places.eq = places.midi_effects + 9 + EQ_HEIGHT
    places.gain = places.eq + 4 + GAIN_HEIGHT
    places.setting = places.gain + 8 + SLOT
    places.height = places.setting + 8 -- of the whole strip
    return places
  end

  -- In all functions below "strip" is the table that strips.draw() makes.

  -- the upper edge of a part in real pixels, or nil when nothing of it can be seen
  local function visible(strip, place, height)
    local y = strip.base - px(place)
    if y + px(height or SLOT) > strip.top and y < U.h then
      return y
    end
  end

  -- ---------------- Name ----------------
  local function select_track(track, scroll_mixer)
    U.change("Select track", function()
      r.SetOnlyTrackSelected(track)
      if scroll_mixer then
        r.SetMixerScroll(track)
      end
    end)
  end

  local function open_name_menu(strip)
    local track = strip.track
    local function command(name)
      return function()
        r.SetOnlyTrackSelected(track)
        r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_" .. name), 0)
      end
    end
    U.menu({
      {
        "Rename",
        function()
          common.rename_track(track, strip.id .. "_name")
        end,
      },
      {
        "Select in Track List",
        function()
          select_track(track)
        end,
      },
      { "-" },
      { "Freeze", command("FREEZE_ON") },
      { "Unfreeze", command("FREEZE_OFF") },
    })
  end

  local function draw_name(strip)
    local y = visible(strip, NAME, NAME_HEIGHT)
    if not y then
      return
    end
    local id, track = strip.id .. "_name", strip.track
    local x, width, height = strip.left + px(5), strip.full_width - px(10), px(NAME_HEIGHT)
    if not U.typing(id, x, y, width, height, 11, COLOR.text, "c") then
      U.text(common.track_name(track), x, y, width, height, 11, COLOR.text, "c")
    end
    if strip.is_master then
      U.hit(id .. "box", x, y, width, height)
      return
    end
    local hit = U.hit(id .. "box", x, y, width, height, "Double-click to rename")
    if hit.double then
      common.rename_track(track, id)
      mouse.held = nil
    elseif hit.click and strip.is_target then
      select_track(track, true)
    elseif hit.right then
      open_name_menu(strip)
    end
  end

  -- ---------------- Mute, solo, record, monitoring ----------------
  local BLACK = { 20, 20, 20 } -- the letter on the bright solo button

  local function draw_mute(strip, y)
    local track = strip.track
    local is_muted = track_value(track, "B_MUTE") == 1
    if not strip.is_master then
      is_muted = select(2, r.GetTrackUIMute(track))
    end
    local look = { color = is_muted and COLOR.mute, bold = true }
    if button(strip.id .. "_mute", strip.x, y, strip.half, px(SLOT), "M", "Mute", look).click then
      U.change(strip.is_master and "Mute output on/off" or "Mute track on/off", function()
        if strip.is_master then
          r.SetMediaTrackInfo_Value(track, "B_MUTE", is_muted and 0 or 1)
        else
          r.SetTrackUIMute(track, -1, 0)
        end
      end)
    end
  end

  local function draw_solo(strip, y)
    local track, is_lit, tip = strip.track, nil, "Solo"
    if strip.is_master then
      is_lit = r.AnyTrackSolo(0)
      tip = "Lit when any track is solo. Click: end all solos"
    else
      is_lit = track_value(track, "I_SOLO") > 0
    end
    local look = { color = is_lit and COLOR.solo, ink = is_lit and BLACK, bold = true }
    if not button(strip.id .. "_solo", strip.x2, y, strip.half, px(SLOT), "S", tip, look).click then
      return
    end
    if not strip.is_master then
      U.change("Solo track on/off", function()
        r.SetTrackUISolo(track, -1, 0)
      end)
    elseif is_lit then
      r.Main_OnCommand(ACTION_UNSOLO_ALL, 0)
      U.dirty = true
    end
  end

  local function draw_mute_and_solo(strip)
    local y = visible(strip, MUTE)
    if y then
      draw_mute(strip, y)
      draw_solo(strip, y)
    end
  end

  -- the values of I_RECMON
  local MONITOR_OFF, MONITOR_AUTO = 0, 2

  -- "R" and "I": one button in two halves
  local function draw_record_and_monitor(strip, y)
    local track, height = strip.track, px(SLOT)
    local record_width = (strip.half - px(1)) // 2 + 1
    local monitor_width = strip.half - px(1) - record_width
    local monitor_x = strip.x2 + strip.half - monitor_width

    local is_armed = track_value(track, "I_RECARM") == 1
    local look = { color = is_armed and COLOR.rec, bold = true, half = "left" }
    local id = strip.id .. "_arm"
    if button(id, strip.x2, y, record_width, height, "R", "Record enable", look).click then
      U.change("Record enable on/off", function()
        r.SetTrackUIRecArm(track, -1, 0)
      end)
    end

    local mode = track_integer(track, "I_RECMON")
    local is_on = mode > MONITOR_OFF
    look = { bold = true, half = "right" }
    id = strip.id .. "_monitor"
    local letter = mode == MONITOR_OFF and "I" or ""
    if button(id, monitor_x, y, monitor_width, height, letter, "Input monitoring", look).click then
      U.change("Input monitoring on/off", function()
        r.SetTrackUIInputMonitor(track, is_on and 0 or 1, 0)
      end)
    end
    if is_on then -- a lit "I"
      local bar = max(2, px(2))
      local bar_x = monitor_x + (monitor_width - bar) // 2
      U.rect(bar_x, y + px(6), bar, px(8), COLOR.input, mode == MONITOR_AUTO and 0.6 or 1)
    end
  end

  local function draw_record(strip)
    local y = visible(strip, RECORD)
    if not y then
      return
    end
    if not strip.is_master then
      draw_record_and_monitor(strip, y)
      return
    end
    local id, tip = strip.id .. "_bounce", "Bounce: render the project"
    if button(id, strip.x2, y, strip.half, px(SLOT), "Bnc", tip, { bold = true }).click then
      r.Main_OnCommand(ACTION_RENDER, 0)
    end
  end

  -- ---------------- Fader and meter ----------------
  -- Both have the same length, as in Logic. The fader follows the law that is set in REAPER.
  local LOWEST, HIGHEST = -150, 12 -- dB
  local LONG_DASHES = { 12, 6, 0, -6, -12, -24, -42, -150 }
  local SHORT_DASHES =
    { 10, 8, 4, 2, -2, -4, -8, -10, -15, -18, -21, -27, -30, -34, -38, -48, -56, -66 }
  local METER_NUMBERS = { 0, 3, 6, 9, 12, 15, 18, 21, 24, 30, 35, 40, 45, 50, 60 } -- dB below 0
  local CAP_LINE = 17 -- the row of the line on the picture of the fader cap

  -- dB -> place on the fader, 0 to 1
  local function place_of(db)
    return r.DB2SLIDER(db) / 1000
  end

  local function set_volume(track, db, is_final)
    local volume = common.from_db(max(LOWEST, min(HIGHEST, db)))
    r.SetTrackUIVolume(track, volume, false, is_final, 0)
    U.dirty = true
  end

  local function draw_fader_scale(x, zero, way)
    local slit_width, line = px(2), max(1, px(1))
    local function dash(db, length, color)
      U.rect(x - length, zero + floor((1 - place_of(db)) * way + 0.5), length, line, color)
    end
    U.rect(x, zero - px(1), slit_width, way + px(2) + line, COLOR.slit)
    for _, db in ipairs(LONG_DASHES) do
      dash(db, px(11), db == 0 and COLOR.text or COLOR.dash)
    end
    for _, db in ipairs(SHORT_DASHES) do
      dash(db, px(4), COLOR.dash)
    end
  end

  -- numbers, dashes, a dot for every dB, then a dark block with two bars
  local function draw_meter(strip, zero, way)
    local track, line = strip.track, max(1, px(1))
    local x, bar, gap = strip.x + px(52), px(3), px(2)
    local function row_of(db)
      return zero + floor((1 - U.level(-db)) * way + 0.5)
    end
    U.box(x, zero - px(2), 2 * bar + 3 * gap, way + px(4), px(2), COLOR.block)
    for db = 0, 60 do
      if db <= 50 or db % 2 == 0 then
        U.rect(x - px(1), row_of(db), line, line, COLOR.dot)
      end
    end
    for _, db in ipairs(METER_NUMBERS) do
      local y = row_of(db)
      U.text(tostring(db), x - px(25), y - px(6), px(20), px(12) + line, 7, COLOR.number, "r")
      U.rect(x - px(4), y, px(3), line, COLOR.dash)
    end
    -- the toolkit reads it at every step, also between two drawings
    local function read()
      if not common.track_exists(track) then
        return LOWEST, LOWEST
      end
      return common.to_db(r.Track_GetPeakInfo(track, 0)),
        common.to_db(r.Track_GetPeakInfo(track, 1))
    end
    U.meter(strip.id .. "_meter", x + gap, zero, bar, gap, way, read, strip.top)
  end

  -- Moves the fader with the mouse. Returns its place, 0 to 1.
  local function answer_fader(strip, hit, way, volume)
    local track, id = strip.track, strip.id .. "_fader"
    local place = place_of(common.to_db(volume))
    if hit.double or (hit.press and mouse.alt) then
      set_volume(track, 0, true)
      mouse.held = nil
    elseif hit.press then
      common.drag = { id = id, track = track, undo = "Volume", start = place, start_y = mouse.y }
    elseif hit.held and hit.moved and common.is_dragging(id, track) then
      local drag = common.drag
      -- Shift pressed or let go on the way: go on from here. At first is_fine is nil, so a drag starts
      -- where the mouse has moved for the first time
      if drag.is_fine ~= mouse.shift then
        drag.is_fine = mouse.shift
        drag.start, drag.start_y = drag.now or drag.start, mouse.y
      end
      -- without Shift the line of the cap stays under the mouse
      local speed = mouse.shift and 0.1 or 1
      place = max(0, min(1, drag.start - (mouse.y - drag.start_y) / way * speed))
      drag.now = place
      set_volume(track, r.SLIDER2DB(place * 1000), false)
    end
    if hit.release and common.is_dragging(id, track) then
      local now = common.drag.now
      if now then
        set_volume(track, r.SLIDER2DB(now * 1000), true)
      end
      common.drag = nil
    end
    return place
  end

  local function draw_fader(strip, volume)
    local way = px(FADER_WAY)
    -- the row of the highest line of the fader, and of 0 dB on the meter
    local zero = strip.base - px(FADER)
    if zero + way + px(8) <= strip.top or zero >= U.h then
      return
    end
    local slit_x = strip.x + px(17)
    draw_fader_scale(slit_x, zero, way)
    draw_meter(strip, zero, way)

    local cap_width, cap_height = U.size("cap")
    local line = floor(CAP_LINE * U.k + 0.5)
    local tip
    if not common.drag then
      tip = "Volume. Drag, with Shift for small steps, double-click or Alt-click for 0 dB"
    end
    local hit = U.hit(strip.id .. "_fader", strip.x, zero - line, px(30), way + cap_height, tip)
    local place = answer_fader(strip, hit, way, volume)
    local cap_x = slit_x + (px(2) - cap_width) // 2
    local cap_y = zero - line + floor((1 - place) * way + 0.5)
    U.image("cap", cap_x, cap_y)
    if hit.over or hit.held then
      U.box(cap_x + 1, cap_y + 1, cap_width - 2, line * 2 - 1, px(4), COLOR.hover, 0.07)
    end
  end

  -- ---------------- Volume and peak as numbers ----------------
  local one_decimal = common.decimals("%.1f")

  local function volume_text(volume)
    local db = common.to_db(volume)
    return db <= -149 and "-inf" or one_decimal(db)
  end

  -- the highest level since it was cleared, in dB. REAPER returns a hundredth of that
  function strips.peak_of(track)
    return max(r.Track_GetPeakHoldDB(track, 0, false), r.Track_GetPeakHoldDB(track, 1, false)) * 100
  end

  local function peak_text(peak)
    if peak <= -149 then
      return ""
    elseif peak <= -99.95 then -- no room for a decimal
      return common.decimals("%.0f")(peak)
    end
    return one_decimal(peak)
  end

  local function draw_volume_field(strip, y, volume)
    local track, id = strip.track, strip.id .. "_value"
    local x, width, height = strip.x, strip.half, px(SLOT)
    local hit = U.hit(id, x, y, width, height, "Volume in dB: double-click to type")
    if not U.typing(id, x + px(3), y, width - px(6), height, 11, COLOR.text, "c") then
      U.text(volume_text(volume), x + px(1), y, width - px(2), height, 11, COLOR.text, "c")
    end
    if hit.double then
      mouse.held = nil
      common.ask(id, volume_text(volume), function(text)
        local db = text:lower():find("inf") and LOWEST or common.parse_number(text)
        if db and common.track_exists(track) then
          set_volume(track, db, true)
        end
      end)
    end
  end

  local function draw_peak_field(strip, y)
    local track, x, width, height = strip.track, strip.x2, strip.half, px(SLOT)
    local peak = strips.peak_of(track)
    local ink = peak > 0 and COLOR.clip or COLOR.peak
    U.text(peak_text(peak), x + px(1), y, width - px(2), height, 11, ink, "c")
    if U.hit(strip.id .. "_peak", x, y, width, height, "Highest level: click to clear").click then
      r.Track_GetPeakHoldDB(track, 0, true)
      r.Track_GetPeakHoldDB(track, 1, true)
      U.dirty = true
    end
  end

  local function draw_numbers(strip, volume)
    local y = visible(strip, VOLUME)
    if y then
      U.box(strip.x, y, strip.half, px(SLOT), px(ROUND), COLOR.number_field)
      U.box(strip.x2, y, strip.half, px(SLOT), px(ROUND), COLOR.number_field)
      draw_volume_field(strip, y, volume)
      draw_peak_field(strip, y)
    end
  end

  -- ---------------- Pan ----------------
  local PAN_STEPS = 64 -- shown as -64 to +64, as in Logic
  local PIXELS_FOR_PAN, PIXELS_FOR_PAN_FINE = 75, 600 -- from the middle to one side

  local function set_pan(track, pan, is_final)
    r.SetTrackUIPan(track, max(-1, min(1, pan)), false, is_final, 0)
    U.dirty = true
  end

  local function type_pan(track, id, pan)
    local shown = floor(pan * PAN_STEPS + 0.5)
    if pan < 0 then -- a half goes away from the middle on both sides
      shown = floor(pan * PAN_STEPS - 0.5 + 0.999)
    end
    common.ask(id, tostring(shown), function(text)
      local steps = common.parse_number(text)
      if steps and common.track_exists(track) then
        set_pan(track, steps / PAN_STEPS, true)
      end
    end)
  end

  -- Turns the knob with the mouse. Returns the pan, -1 to 1.
  local function answer_pan(strip, hit, id, pan)
    local track = strip.track
    if hit.press and mouse.alt then
      set_pan(track, 0, true)
      mouse.held = nil
    elseif hit.double then
      mouse.held = nil
      type_pan(track, id, pan)
    elseif hit.press then
      common.drag = { id = id, track = track, undo = "Pan", start = pan }
    elseif hit.held and hit.moved and common.is_dragging(id, track) then
      local drag = common.drag
      local way = mouse.shift and PIXELS_FOR_PAN_FINE or PIXELS_FOR_PAN
      pan = max(-1, min(1, drag.start - (hit.dy - hit.dx) / U.k / way))
      drag.now = pan
      set_pan(track, pan, false)
    end
    if hit.release and common.is_dragging(id, track) then
      if common.drag.now then
        set_pan(track, common.drag.now, true)
      end
      common.drag = nil
    end
    return pan
  end

  local function draw_pan(strip)
    local y = visible(strip, PAN, PAN_HEIGHT)
    if not y then
      return
    end
    local id, size = strip.id .. "_pan", U.size("knob")
    local x = strip.x + (strip.width - size) // 2
    local _, _, pan = r.GetTrackUIVolPan(strip.track)
    local tip = "Pan. Drag, double-click to type, Alt-click for the middle"
    local hit = U.hit(id, x, y, size, size, tip)
    pan = answer_pan(strip, hit, id, pan)
    local MIDDLE_FRAME = 50 -- of the picture
    U.image("knob", x, y, 1, floor((pan + 1) * MIDDLE_FRAME + 0.5))

    if U.edit and U.edit.id == id then
      local field_y = y + size // 2 - px(8)
      U.box(x, field_y, size, px(16), px(3), COLOR.number_field)
      U.typing(id, x + px(2), field_y, size - px(4), px(16), 11, COLOR.text, "c")
    elseif hit.over or hit.held then
      local steps = floor(math.abs(pan) * PAN_STEPS + 0.5)
      local text = "0"
      if steps ~= 0 then
        text = (pan < 0 and "-" or "+") .. steps
      end
      U.text(text, x, y, size, size, 11, COLOR.text, "c")
    end
  end

  -- ---------------- Automation ----------------
  -- the values of I_AUTOMODE: the name on the button and in the menu, the colour of the button
  local AUTOMATION_MODES = {
    [0] = { name = "Trim", menu = "Trim (off, moves the whole curve)" },
    { name = "Read", menu = "Read", ink = "read" },
    { name = "Touch", menu = "Touch", color = "touch" },
    { name = "Write", menu = "Write", color = "write" },
    { name = "Latch", menu = "Latch", color = "latch" },
    { name = "Preview", menu = "Latch Preview", color = "preview" },
  }
  local AUTOMATION_MENU_ORDER = { 0, 1, 2, 4, 5, 3 }

  local function open_automation_menu(track, now, x, y)
    local menu = {}
    for i, number in ipairs(AUTOMATION_MENU_ORDER) do
      local mode = AUTOMATION_MODES[number]
      menu[i] = {
        mode.menu,
        function()
          local undo = "Automation mode " .. mode.name
          common.change_each(undo, common.selected_with(track), function(each_track)
            r.SetTrackAutomationMode(each_track, number)
          end)
        end,
        on = now == number,
      }
    end
    U.menu(menu, x, y)
  end

  local function draw_automation(strip)
    local y = visible(strip, AUTOMATION)
    if not y then
      return
    end
    local now = track_integer(strip.track, "I_AUTOMODE")
    local mode = AUTOMATION_MODES[now] or AUTOMATION_MODES[0]
    local look = { color = mode.color and COLOR[mode.color], ink = mode.ink and COLOR[mode.ink] }
    local id, height = strip.id .. "_auto", px(SLOT)
    local hit = button(id, strip.x, y, strip.width, height, mode.name, "Automation mode", look)
    if hit.press then
      mouse.held = nil
      open_automation_menu(strip.track, now, strip.x, y + height)
    end
  end

  -- ---------------- Sends and audio effects ----------------
  local function draw_sends(strip)
    if strip.is_master then
      return
    end
    local places = strip.places
    local sends = common.sends(strip.track)
    for i, send in ipairs(sends) do
      local y = visible(strip, places.sends - (i - 1) * SLOT_STEP)
      if y then
        routing.send(strip.id .. "_send" .. i, strip.track, send, strip.x, y, strip.width)
      end
    end
    local y = visible(strip, places.sends - #sends * SLOT_STEP)
    if y then
      local low = #sends >= max(1, places.most_sends)
      local id = strip.id .. "_newsend"
      routing.free_send(id, strip.track, strip.x, y, strip.width, low, #sends == 0)
    end
  end

  -- on a dark ground as long as the longer list of both strips
  local function draw_effects(strip)
    local places, track = strip.places, strip.track
    local ground_y = visible(strip, places.effects, places.effects_height)
    if not ground_y then
      return
    end
    local x, width = strip.x, strip.width
    U.box(x, ground_y, width, px(places.effects_height), px(ROUND), COLOR.empty)

    local _, effects = plugins_around(track, strip.instrument)
    local count = #effects
    for i, index in ipairs(effects) do
      local y = visible(strip, places.effects - (i - 1) * SLOT_STEP)
      if y then
        slots.plugin(strip.id .. "_fx" .. index, track, index, x, y, width, COLOR.fx)
      end
    end

    local height = min(SLOT, places.effects_height - count * SLOT_STEP)
    local y = visible(strip, places.effects - count * SLOT_STEP, height)
    if y then
      common.free_slot(strip.id .. "_newfx", x, y, width, px(height), {
        text = count == 0 and "Audio FX" or nil,
        tip = "Insert a plug-in",
        low = height < SLOT,
        on_ground = true,
        open_menu = function(menu_x, menu_y)
          slots.open_effect_menu(track, menu_x, menu_y)
        end,
      })
      slots.add_target(track, r.TrackFX_GetCount(track), x, y, width, px(height))
    end
  end

  -- ---------------- Input or instrument ----------------
  local INPUT_STEREO = common.INPUT_STEREO
  local NOT_MONO_OR_STEREO = common.INPUT_MULTICHANNEL | common.INPUT_MIDI

  -- the slot of the output has a switch for stereo and mono here
  local function draw_mono_switch(strip, y)
    local is_mono = r.GetToggleCommandState(ACTION_MASTER_MONO) == 1
    local id, height = strip.id .. "_mono", px(SLOT)
    if button(id, strip.x, y, strip.width, height, "", "Stereo or mono output").click then
      r.Main_OnCommand(ACTION_MASTER_MONO, 0)
      U.dirty = true
    end
    local icon = is_mono and "i_mono" or "i_stereo"
    U.icon(icon, strip.x, y, strip.width, height, 0.95)
  end

  -- the small button in front of an audio input: one ring for mono, two for stereo
  local function draw_input_format(strip, y, width, input)
    local is_stereo = input & INPUT_STEREO ~= 0
    local tip = "Mono input: click for stereo"
    if is_stereo then
      tip = "Stereo input: click for mono"
    end
    local id, height = strip.id .. "_format", px(SLOT)
    if button(id, strip.x, y, width, height, "", tip, { half = "left" }).click then
      common.change_each("Input format", common.selected_with(strip.track), function(track)
        local old = track_integer(track, "I_RECINPUT")
        if old < 0 or old & NOT_MONO_OR_STEREO ~= 0 then
          return false
        end
        local new = is_stereo and old & ~INPUT_STEREO or old | INPUT_STEREO
        r.SetMediaTrackInfo_Value(track, "I_RECINPUT", new)
      end)
    end
    U.icon(is_stereo and "i_stereo" or "i_mono", strip.x, y, width, height, 0.95)
  end

  local function draw_input(strip, y)
    local track, x, half = strip.track, strip.x, nil
    local name = common.input_name(track)
    local input = track_integer(track, "I_RECINPUT")
    local is_stack = track_value(track, "I_FOLDERDEPTH") == 1
    if is_stack then
      name = "Stack"
    elseif input >= 0 and input & NOT_MONO_OR_STEREO == 0 then
      local format_width = px(20)
      draw_input_format(strip, y, format_width, input)
      x, half = x + format_width + px(1), "right"
      name = name:gsub("^Input ", "In ")
    end
    local is_quiet = is_stack or name == "No Input"
    local look = { ink = is_quiet and COLOR.set_text, half = half }
    local width, height = strip.x + strip.width - x, px(SLOT)
    local tip = "Input. The menu also has the instruments"
    if button(strip.id .. "_input", x, y, width, height, name, tip, look).press then
      mouse.held = nil
      U.menu({
        { "Instrument", sub = slots.instrument_menu(track) },
        {
          "Input…",
          function()
            common.open_input_menu(track, x, y)
          end,
        },
      }, x, y + height)
    end
  end

  local function draw_input_or_instrument(strip)
    local y = visible(strip, strip.places.input)
    if not y then
      return
    end
    if strip.instrument >= 0 then
      local id, index = strip.id .. "_inst", strip.instrument
      slots.plugin(id, strip.track, index, strip.x, y, strip.width, COLOR.instrument)
    elseif strip.is_master then
      draw_mono_switch(strip, y)
    else
      draw_input(strip, y)
    end
  end

  -- ---------------- MIDI effects ----------------
  -- the plug-ins in front of the instrument
  local function draw_midi_effects(strip)
    local places, track = strip.places, strip.track
    local has_room = places.midi_effects > places.input
    if not has_room or strip.is_master or not (strip.instrument >= 0 or has_midi(track)) then
      return
    end
    local midi_effects = plugins_around(track, strip.instrument)
    local count = #midi_effects
    for i, index in ipairs(midi_effects) do
      local y = visible(strip, places.midi_effects - (i - 1) * SLOT_STEP)
      if y then
        local id = strip.id .. "_midi" .. index
        slots.plugin(id, track, index, strip.x, y, strip.width, COLOR.midifx)
      end
    end
    local height = min(SLOT, places.midi_effects_height - count * SLOT_STEP)
    local y = visible(strip, places.midi_effects - count * SLOT_STEP, height)
    if y then
      common.free_slot(strip.id .. "_newmidi", strip.x, y, strip.width, px(height), {
        text = count == 0 and "MIDI FX" or nil,
        tip = "Insert a MIDI effect",
        low = height < SLOT,
        open_menu = function(menu_x, menu_y)
          slots.open_midi_effect_menu(track, max(0, strip.instrument), menu_x, menu_y)
        end,
      })
    end
  end

  -- ---------------- Channel strip setting ----------------
  local function draw_setting(strip)
    local y = visible(strip, strip.places.setting)
    if not y then
      return
    end
    local name = slots.setting_name(strip.track)
    local look
    if name == "" then
      name, look = "Setting", { ink = COLOR.set_text }
    end
    local id, height = strip.id .. "_setting", px(SLOT)
    local tip = "Channel strip settings: load and save all plug-ins of this strip"
    if button(id, strip.x, y, strip.width, height, name, tip, look).press then
      mouse.held = nil
      slots.open_setting_menu(strip.track, strip.x, y + height)
    end
  end

  -- ---------------- The strip ----------------
  -- side     "L", or "R" for the strip of the target at the right
  -- left, full_width   the part of the panel that it has
  -- top      the settings of region and track end here
  -- places   from strips.measure()
  -- base     the lower edge of the strips, below the panel when they are scrolled
  function strips.draw(side, track, left, full_width, top, places, base)
    local width = min(full_width - px(6), px(WIDTH))
    local x = left + (full_width - width) // 2
    local half = (width - px(3)) // 2 -- of a button that shares its row with another one
    local strip = {
      id = side,
      is_target = side == "R",
      track = track,
      is_master = track == r.GetMasterTrack(0),
      left = left,
      full_width = full_width,
      x = x,
      width = width,
      half = half,
      x2 = x + width - half, -- of the second one
      top = top,
      base = base,
      places = places,
    }

    U.clip(left, top, full_width, U.h - top)
    draw_name(strip)
    draw_mute_and_solo(strip)
    draw_record(strip)
    local _, volume = r.GetTrackUIVolPan(track)
    draw_fader(strip, volume)
    draw_numbers(strip, volume)
    draw_pan(strip)
    draw_automation(strip)
    local y = visible(strip, GROUP)
    if y and not strip.is_master then
      routing.group(side .. "_group", track, x, y, width)
    end
    y = visible(strip, OUTPUT)
    if y then
      routing.output(side .. "_out", track, x, y, width)
    end
    -- asked only now: Freeze in the menu of the name may have changed the plug-ins
    strip.instrument = r.TrackFX_GetInstrument(track) -- -1: none
    draw_sends(strip)
    draw_effects(strip)
    draw_input_or_instrument(strip)
    draw_midi_effects(strip)
    y = visible(strip, places.eq, EQ_HEIGHT)
    if y then
      slots.eq(side .. "_eq", track, x, y, width, px(EQ_HEIGHT))
    end
    y = visible(strip, places.gain, GAIN_HEIGHT)
    if y then
      slots.gain_reduction(side, track, x, y, width, px(GAIN_HEIGHT), top)
    end
    draw_setting(strip)
    U.clip()
  end

  return strips
end
