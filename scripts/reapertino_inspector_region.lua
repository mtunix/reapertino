-- The region part of the inspector: which settings the selected regions have, and what each of them
-- changes in REAPER. Regions are REAPER's items.
--
-- The values are REAPER's own, except for quantize, swing, delay, dynamics and so on of MIDI regions:
-- those are kept and applied by reapertino_region_quantize.lua. The lines themselves are drawn by
-- reapertino_inspector_settings.lua.
--
-- From top to bottom: helpers, one function per line of the panel, then for each kind of region the
-- groups with their lines.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
-- transposes and turns around what Flex Pitch has corrected, too
local pitch_envelopes = dofile(HERE .. "reapertino_pitch_tune.lua")
local floor, max, min = math.floor, math.max, math.min

local ACTION_REVERSE_TAKES = 41051 -- Item properties: Toggle take reverse
local TICKS_PER_QUARTER = 960

return function(inspector)
  local U, common, settings = inspector.U, inspector.common, inspector.settings
  local core, quantize = inspector.core, inspector.quantize
  local change_each = common.change_each
  local decimals, signed = common.decimals, common.signed
  local DARK = U.look.variant == "dark13"

  -- ---------------- Helpers ----------------
  local get_take = r.GetActiveTake
  local item_value = r.GetMediaItemInfo_Value
  local set_item = r.SetMediaItemInfo_Value
  local take_value = r.GetMediaItemTakeInfo_Value
  local set_take = r.SetMediaItemTakeInfo_Value

  local function region_name(item)
    local take = get_take(item)
    if not take then
      return "Empty Region"
    end
    local name = r.GetTakeName(take)
    return name ~= "" and name or "Region"
  end

  local function rename_regions(items)
    local old = #items == 1 and region_name(items[1]) or ""
    common.ask("name_region", old, function(name)
      change_each("Name regions", items, function(item)
        local take = r.ValidatePtr2(0, item, "MediaItem*") and get_take(item)
        if not take then
          return false
        end
        r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
      end)
    end)
  end

  -- "midi", "audio", "empty" (without a take), or "mixed"
  local function kind_of(items)
    local kind
    for _, item in ipairs(items) do
      local take = get_take(item)
      local this = "empty"
      if take then
        this = r.TakeIsMIDI(take) and "midi" or "audio"
      end
      if kind and kind ~= this then
        return "mixed"
      end
      kind = this
    end
    return kind
  end

  -- what get(item) returns when it is the same for all regions, else "mixed"
  local function shared(items, get)
    local first = get(items[1])
    for i = 2, min(#items, common.MOST_COMPARED) do
      if get(items[i]) ~= first then
        return "mixed"
      end
    end
    return first
  end

  -- a line with a number field. See "Number field" in reapertino_inspector_settings.lua
  local function number_row(id, label, items, field)
    field.things, field.pointer_type = items, "MediaItem*"
    return {
      draw = function()
        settings.number(id, label, field)
      end,
    }
  end

  -- ---------------- Colour, mute, lock ----------------
  -- the colour that REAPER draws it in: of the take, the item or the track. nil: the grey of the theme
  local function region_color(item)
    local take = get_take(item)
    local color = take and common.color_of(floor(take_value(take, "I_CUSTOMCOLOR")))
    color = color or common.color_of(floor(item_value(item, "I_CUSTOMCOLOR")))
    if color then
      return color
    end
    local track = r.GetMediaItem_Track(item)
    return common.color_of(common.track_integer(track, "I_CUSTOMCOLOR"))
  end

  local function color_row(items)
    local function pick(native)
      change_each("Region color", items, function(item)
        local take = get_take(item)
        if take then
          set_take(take, "I_CUSTOMCOLOR", 0)
        end
        set_item(item, "I_CUSTOMCOLOR", native)
      end)
    end
    return {
      height = settings.TALL,
      draw = function()
        settings.color("region_color", "Color", region_color(items[1]), pick)
      end,
    }
  end

  local function mute_row(items)
    local function draw()
      local muted = shared(items, function(item)
        return item_value(item, "B_MUTE") == 1
      end)
      settings.check("region_mute", "Mute", muted, function()
        local new = muted == true and 0 or 1
        change_each("Mute regions on/off", items, function(item)
          set_item(item, "B_MUTE", new)
        end)
      end, "Mute the region")
    end
    return { draw = draw }
  end

  local LOCKED = 1 -- the bit of C_LOCK that REAPER uses

  local function is_locked(item)
    return floor(item_value(item, "C_LOCK")) & LOCKED == LOCKED
  end

  local function lock_row(items)
    local function draw()
      local locked = shared(items, is_locked)
      settings.check("region_lock", "Lock Time Position", locked, function()
        local new = locked == true and 0 or LOCKED
        change_each("Lock regions on/off", items, function(item)
          set_item(item, "C_LOCK", floor(item_value(item, "C_LOCK")) & ~LOCKED | new)
        end)
      end, "The region stays where it is")
    end
    return { draw = draw }
  end

  -- ---------------- Loop ----------------
  -- Our command Loop (toggle_loop in reapertino_core.lua) writes into the region how long it was
  -- before and how long it made it. A region can also repeat without that command, or somebody has
  -- pulled its end since then.
  local LOOP_KEY = "P_EXT:reapertino_loop"
  local SAME_LENGTH = 1e-3 -- seconds

  -- how long one pass of the source lasts, in seconds at the normal speed
  local function source_length(item, take)
    local length, in_quarters = r.GetMediaSourceLength(r.GetMediaItemTake_Source(take))
    if in_quarters then
      local start = item_value(item, "D_POSITION")
      length = r.TimeMap2_QNToTime(0, r.TimeMap2_timeToQN(0, start) + length) - start
    end
    return length
  end

  -- Does the region repeat? When it does so without our command, the length of one pass comes second.
  local function loop_state(item)
    local length = item_value(item, "D_LENGTH")
    local _, saved = r.GetSetMediaItemInfo_String(item, LOOP_KEY, "", false)
    local looped_length = tonumber(saved:match("^%S+ %S+ (%S+)"))
    if looped_length and math.abs(looped_length - length) < SAME_LENGTH then
      return true
    end

    local take = get_take(item)
    if not take or not r.GetMediaItemTake_Source(take) or item_value(item, "B_LOOPSRC") ~= 1 then
      return false
    end
    local pass = source_length(item, take)
    if pass < SAME_LENGTH then
      return false
    end
    -- a region that begins in the middle of a pass (split, or its left edge moved): when less than
    -- half of that pass is left, the next one counts to it
    local left = pass - take_value(take, "D_STARTOFFS") % pass
    if left < pass / 2 then
      left = left + pass
    end
    local one_pass = left / take_value(take, "D_PLAYRATE")
    if length <= one_pass + SAME_LENGTH then
      return false
    end
    local length_before = tonumber(saved:match("^%S+"))
    if length_before and length_before < length - SAME_LENGTH then
      return true, length_before
    end
    return true, one_pass
  end

  -- the regions that repeat without our command: {[item] = length of one pass}
  local function looped_by_others(items)
    local lengths = {}
    for _, item in ipairs(items) do
      local _, one_pass = loop_state(item)
      lengths[item] = one_pass
    end
    return lengths
  end

  local function loop_row(items)
    local function draw()
      local looped = shared(items, loop_state)
      settings.check("region_loop", "Loop", looped, function()
        local lengths = looped == true and looped_by_others(items) or {}
        if not next(lengths) then
          core.toggle_loop()
          U.dirty = true
          return
        end
        change_each("Loop regions on/off", items, function(item)
          if not lengths[item] or item_value(item, "C_LOCK") ~= 0 then
            return false
          end
          set_item(item, "D_LENGTH", lengths[item])
          r.GetSetMediaItemInfo_String(item, LOOP_KEY, "", true)
          dofile(HERE .. "reapertino_loop_notes.lua").restore(item)
        end)
      end, "Repeat the region up to the next one")
    end
    return { draw = draw }
  end

  -- ---------------- Position and length ----------------
  -- Both are shown as bar, beat, sixteenth and tick. Bars may have any time signature.

  local function to_quarters(time)
    return r.TimeMap2_timeToQN(0, time)
  end
  local function to_time(quarters)
    return r.TimeMap2_QNToTime(0, quarters)
  end

  -- how many quarter notes the bar at this time has, and one of its beats
  local function bar_and_beat(time)
    local _, _, beats, _, denominator = r.TimeMap2_timeToBeats(0, time)
    return beats * 4 / denominator, 4 / denominator
  end

  -- the number of the first bar, a setting of the project. Without SWS it is 1
  local function first_bar()
    local offset = r.SNM_GetIntConfigVar and r.SNM_GetIntConfigVar("projmeasoffs", 0) or 0
    return offset + 1
  end

  -- how many quarter notes one step of each of the four numbers is
  local function units_at(time)
    local bar, beat = bar_and_beat(time)
    return { bar, beat, 1 / 4, 1 / TICKS_PER_QUARTER }
  end

  -- quarter notes -> bars, beats, sixteenths, ticks
  local function divide(quarters, bar, beat)
    local ticks = floor(quarters * TICKS_PER_QUARTER + 0.5)
    local bar_ticks = floor(bar * TICKS_PER_QUARTER + 0.5)
    local beat_ticks = floor(beat * TICKS_PER_QUARTER + 0.5)
    local sixteenth_ticks = TICKS_PER_QUARTER // 4
    local bars = ticks // bar_ticks
    ticks = ticks - bars * bar_ticks
    local rest = ticks % beat_ticks
    return bars, ticks // beat_ticks, rest // sixteenth_ticks, rest % sixteenth_ticks
  end

  local function position_numbers(time)
    local beats, measure = r.TimeMap2_timeToBeats(0, time)
    local bar, beat = bar_and_beat(time)
    local bars, whole_beats, sixteenths, ticks = divide(beats * beat, bar, beat)
    return { measure + bars + first_bar(), whole_beats + 1, sixteenths + 1, ticks + 1 }
  end

  local function length_numbers(start, stop)
    local bar, beat = bar_and_beat(start)
    return { divide(to_quarters(stop) - to_quarters(start), bar, beat) }
  end

  -- What REAPER's own nudge can change (its parameter "nudgewhat"). It moves the regions, so
  -- automation goes along as with the mouse.
  local NUDGE_POSITION, NUDGE_RIGHT_EDGE = 0, 3
  local NUDGE_IN_SECONDS = 1

  local function nudge(items, undo, what, seconds)
    if math.abs(seconds) < 1e-7 then
      return
    end
    if shared(items, is_locked) == true then
      U.say("This region is locked. Take the tick from Lock Time Position first.", true)
      return
    end
    U.change(undo, function()
      r.ApplyNudge(0, 0, what, NUDGE_IN_SECONDS, math.abs(seconds), seconds < 0, 0)
    end)
  end

  -- The field for settings.position(). time: what it shows, earliest: the limit for it
  local function position_field(items, undo, what, time, earliest, units)
    return {
      undo = undo,
      moved = function(part, steps)
        return max(earliest, to_time(to_quarters(time) + steps * units[part]))
      end,
      set = function(new)
        nudge(items, undo, what, max(earliest, new) - time)
      end,
    }
  end

  -- {bar, beat, sixteenth, tick}, as counted from 1 in the panel -> time
  local function typed_position(numbers)
    local measure = max(0, (numbers[1] or 1) - first_bar())
    local bar_start = r.TimeMap2_beatsToTime(0, 0, measure)
    local _, beat = bar_and_beat(bar_start)
    return to_time(
      to_quarters(bar_start)
        + max(0, (numbers[2] or 1) - 1) * beat
        + max(0, (numbers[3] or 1) - 1) * 0.25
        + max(0, (numbers[4] or 1) - 1) / TICKS_PER_QUARTER
    )
  end

  local function position_row(items)
    local tip = "Bar, beat, sixteenth and tick where the region begins.\n"
      .. "Drag one of the numbers, or double-click to type"
    local function draw()
      local function get(item)
        return item_value(item, "D_POSITION")
      end
      local time = get(items[1])
      local first = time -- of all regions: it cannot go below 0
      for i = 2, min(#items, common.MOST_COMPARED) do
        first = min(first, get(items[i]))
      end
      local field =
        position_field(items, "Move regions", NUDGE_POSITION, time, time - first, units_at(time))
      field.tip = tip
      field.numbers = position_numbers(time)
      field.mixed = shared(items, get) == "mixed"
      field.numbers_at = position_numbers
      field.typed = typed_position
      settings.position("region_position", "Position", field)
    end
    return { draw = draw }
  end

  local SHORTEST = 1 / 16 -- quarter notes

  local function length_row(items)
    local tip =
      "Bars, beats, sixteenths and ticks.\nDrag one of the numbers, or double-click to type"
    local function draw()
      local start = item_value(items[1], "D_POSITION")
      local stop = start + item_value(items[1], "D_LENGTH")
      local units = units_at(start)
      local earliest = to_time(to_quarters(start) + SHORTEST)
      local field = position_field(items, "Region length", NUDGE_RIGHT_EDGE, stop, earliest, units)
      field.tip = tip
      field.numbers = length_numbers(start, stop)
      field.mixed = shared(items, function(item)
        return floor(item_value(item, "D_LENGTH") * 1e5 + 0.5)
      end) == "mixed"
      function field.numbers_at(time)
        return length_numbers(start, time)
      end
      function field.typed(numbers)
        local quarters = 0
        for i, number in ipairs(numbers) do
          quarters = quarters + number * units[i]
        end
        return to_time(to_quarters(start) + quarters)
      end
      settings.position("region_length", "Length", field)
    end
    return { draw = draw }
  end

  -- ---------------- Pitch ----------------
  -- REAPER keeps one number of semitones. Transpose is the whole part of it, Fine Tune the rest.
  local function semitones(take)
    return floor(take_value(take, "D_PITCH") + 0.5)
  end

  local function transpose_row(items)
    return number_row("region_transpose", "Transpose", items, {
      undo = "Transpose regions",
      to_text = signed,
      unit = "st",
      step = 0.15,
      round = 1,
      low = -96,
      high = 96,
      normal = 0,
      menu = {
        { 36, "+36" },
        { 24, "+24" },
        { 12, "+12" },
        "-",
        { 0, "0" },
        "-",
        { -12, "-12" },
        { -24, "-24" },
        { -36, "-36" },
      },
      get = function(item)
        local take = get_take(item)
        return take and semitones(take)
      end,
      set = function(item, value)
        local take = get_take(item)
        if not take then
          return false
        end
        local old = take_value(take, "D_PITCH")
        pitch_envelopes.to(take, floor(value + 0.5) + old - floor(old + 0.5))
      end,
      tip = "Semitones, the arrows go by octaves. The notes or the recording themselves stay as they are",
    })
  end

  local function fine_tune_row(items)
    local menu = {}
    for cents = 50, -50, -10 do
      menu[#menu + 1] = { cents, signed(cents) }
    end
    return number_row("region_fine", "Fine Tune", items, {
      undo = "Fine tune regions",
      to_text = signed,
      unit = "ct",
      step = 0.5,
      round = 1,
      low = -50,
      high = 50,
      normal = 0,
      menu = menu,
      get = function(item)
        local take = get_take(item)
        return take and (take_value(take, "D_PITCH") - semitones(take)) * 100
      end,
      set = function(item, value)
        local take = get_take(item)
        if not take then
          return false
        end
        -- half a semitone would already count for the next one
        local cents = min(49.9, max(-49.9, value))
        pitch_envelopes.to(take, semitones(take) + cents / 100)
      end,
      tip = "Hundredths of a semitone",
    })
  end

  -- ---------------- MIDI: quantize and the settings kept with it ----------------
  -- The notes of the region are changed, what was played is kept in the region. See the head of
  -- reapertino_region_quantize.lua, "key" is one of the names there.

  local function kept_row(items, id, label, key, field)
    field.round = 1
    field.normal = quantize.NORMAL[key]
    field.on_release = true -- all notes are written anew
    field.to_text = field.to_text or decimals("%.0f")
    function field.get(item)
      return quantize.get(get_take(item))[key]
    end
    function field.set(item, value)
      return quantize.set(get_take(item), { [key] = floor(value + 0.5) })
    end
    return number_row(id, label, items, field)
  end

  -- the grid of the first region, and whether all have the same
  local function shared_grid(items)
    local grid = quantize.get(get_take(items[1])).grid
    local same = shared(items, function(item)
      return quantize.get(get_take(item)).grid
    end) ~= "mixed"
    return grid, same
  end

  local function quantize_row(items)
    -- in quantize.GRIDS: before these stands a line in the menu
    local FIRST_NOTE, FIRST_TRIPLET = 2, 9
    local function open_menu(x, y)
      local now, same = shared_grid(items)
      local menu = {}
      for i, entry in ipairs(quantize.GRIDS) do
        if i == FIRST_NOTE or i == FIRST_TRIPLET then
          menu[#menu + 1] = { "-" }
        end
        local name, grid = entry[1], entry[2]
        menu[#menu + 1] = {
          name,
          function()
            change_each("Quantize regions", items, function(item)
              -- true: also when it has this grid already, for notes that were added
              return quantize.set(get_take(item), { grid = grid }, true)
            end)
          end,
          on = same and math.abs(now - grid) < 1e-6,
        }
      end
      U.menu(menu, x, y)
    end
    local function draw()
      local grid, same = shared_grid(items)
      local tip = "Moves the notes to the grid. The original timing is kept: Off brings it back"
      settings.choice(
        "region_quantize",
        "Quantize",
        same and quantize.name(grid) or "*",
        open_menu,
        tip
      )
    end
    return { draw = draw }
  end

  -- swing, strength and range do nothing without a grid
  local function quantize_is_off(items)
    return function()
      local grid, same = shared_grid(items)
      return same and grid == 0
    end
  end

  local function swing_row(items)
    return kept_row(items, "region_swing", "Q-Swing", "swing", {
      undo = "Quantize swing",
      unit = "%",
      step = 0.25,
      low = 50,
      high = 75,
      tip = "Moves every second step later: 50 is even, 66 a triplet feel",
      is_faint = quantize_is_off(items),
    })
  end

  local function strength_row(items)
    return kept_row(items, "region_strength", "Q-Strength", "strength", {
      undo = "Quantize strength",
      unit = "%",
      step = 0.5,
      low = 0,
      high = 100,
      tip = "How far the notes move to the grid",
      is_faint = quantize_is_off(items),
    })
  end

  local function range_row(items)
    local tip = "Above 0: notes as near to the grid as this keep their place.\n"
      .. "Below 0: only these move. 960 ticks are a quarter note"
    return kept_row(items, "region_range", "Q-Range", "range", {
      undo = "Quantize range",
      to_text = signed,
      unit = "tk",
      step = 0.5,
      low = -480,
      high = 480,
      tip = tip,
      is_faint = quantize_is_off(items),
    })
  end

  local function velocity_offset_row(items)
    return kept_row(items, "region_velocity", "Velocity Offset", "velocity", {
      undo = "Velocity offset",
      to_text = signed,
      step = 0.5,
      low = -126,
      high = 126,
      tip = "Louder or softer, for all notes. What was played is kept: 0 brings it back",
    })
  end

  local function delay_row(items)
    local WHOLE_NOTE = 4 * TICKS_PER_QUARTER
    local menu = {}
    local function add(ticks)
      local note = WHOLE_NOTE // math.abs(ticks)
      menu[#menu + 1] = { ticks, ("%s  (1/%d Note)"):format(signed(ticks), note) }
    end
    for _, ticks in ipairs({ 480, 240, 120, 60, 30 }) do
      add(ticks)
    end
    menu[#menu + 1] = "-"
    menu[#menu + 1] = { 0, "0" }
    menu[#menu + 1] = "-"
    for _, ticks in ipairs({ -30, -60, -120, -240, -480 }) do
      add(ticks)
    end
    return kept_row(items, "region_delay", "Delay", "delay", {
      undo = "Region delay",
      to_text = signed,
      unit = "tk",
      step = 1,
      low = -960,
      high = 960,
      menu = menu,
      tip = "Plays the notes later or earlier. 960 ticks are a quarter note",
    })
  end

  local function percent_menu(values)
    local menu = {}
    for i, value in ipairs(values) do
      menu[i] = { value, value == 0 and "Fixed" or value .. " %" }
    end
    return menu
  end

  local function dynamics_row(items)
    local tip = "Difference between loud and soft notes. Above 100 it grows, below it gets less,\n"
      .. "0 gives all notes the velocity 64. What was played is kept: 100 brings it back"
    return kept_row(items, "region_dynamics", "Dynamics", "dynamics", {
      undo = "Region dynamics",
      unit = "%",
      step = 1,
      low = 0,
      high = 400,
      menu = percent_menu({ 0, 25, 50, 75, 100, 125, 150, 200, 400 }),
      tip = tip,
    })
  end

  local function gate_row(items)
    return kept_row(items, "region_gate", "Gate Time", "gate", {
      undo = "Region gate time",
      unit = "%",
      step = 1,
      low = 1,
      high = 400,
      menu = percent_menu({ 25, 50, 75, 100, 150, 200, 400 }),
      tip = "Length of the notes. What was played is kept: 100 brings it back",
    })
  end

  local function velocity_scale_row(items)
    return number_row("region_scale", "Velocity Scale", items, {
      undo = "Region velocity",
      to_text = decimals("%.0f"),
      unit = "%",
      step = 0.5,
      round = 1,
      low = 1,
      high = 400,
      normal = 100,
      get = function(item)
        return take_value(get_take(item), "D_VOL") * 100
      end,
      set = function(item, value)
        set_take(get_take(item), "D_VOL", value / 100)
      end,
      tip = "REAPER's own volume of a MIDI region: multiplies the velocities while it plays",
    })
  end

  -- ---------------- Audio: gain, reverse, fades ----------------
  local function gain_text(db)
    if db <= -149 then
      return "-inf"
    end
    local text = decimals("%+.1f")(db)
    return text == "+0.0" and "0.0" or text
  end

  local function gain_row(items)
    return number_row("region_gain", "Gain", items, {
      undo = "Region gain",
      to_text = gain_text,
      unit = "dB",
      step = 0.1,
      round = 0.1,
      low = -60,
      high = 30,
      normal = 0,
      get = function(item)
        return common.to_db(math.abs(take_value(get_take(item), "D_VOL")))
      end,
      set = function(item, value)
        local take = get_take(item)
        if not take then
          return false
        end
        -- below 0 the phase is inverted, that stays
        local sign = take_value(take, "D_VOL") < 0 and -1 or 1
        set_take(take, "D_VOL", sign * common.from_db(value))
      end,
      tip = "Volume of the region",
    })
  end

  local function reverse_row(items)
    local function draw()
      local reversed = shared(items, function(item)
        local source = r.GetMediaItemTake_Source(get_take(item))
        local _, _, _, is_reversed = r.PCM_Source_GetSectionInfo(source)
        return is_reversed == true
      end)
      settings.check("region_reverse", "Reverse", reversed, function()
        U.change("Reverse regions", function()
          U.hidden_regions.deselect()
          r.Main_OnCommand(ACTION_REVERSE_TAKES, 0)
          for i = 0, r.CountSelectedMediaItems(0) - 1 do
            pitch_envelopes.mirror(r.GetSelectedMediaItem(0, i))
          end
        end)
      end, "Play the region backwards")
    end
    return { draw = draw }
  end

  local function fade_length_row(items, id, label, key)
    return number_row(id, label, items, {
      undo = label,
      to_text = decimals("%.0f"),
      unit = "ms",
      step = 4,
      round = 1,
      low = 0,
      high = 600000,
      normal = 0,
      get = function(item)
        return item_value(item, key) * 1000
      end,
      set = function(item, value)
        set_item(item, key, min(value / 1000, item_value(item, "D_LENGTH")))
        set_item(item, key .. "_AUTO", -1) -- no automatic crossfade in its place
      end,
      tip = "Length of the fade",
    })
  end

  local function fade_curve_row(items, id, label, length_key, curve_key)
    local function has_no_fade()
      return shared(items, function(item)
        return item_value(item, length_key) == 0
      end) == true
    end
    return number_row(id .. "_curve", "Curve", items, {
      undo = label .. " curve",
      to_text = signed,
      step = 0.7,
      round = 1,
      low = -99,
      high = 99,
      normal = 0,
      get = function(item)
        return item_value(item, curve_key) * 100
      end,
      set = function(item, value)
        set_item(item, curve_key, value / 100)
        -- REAPER 7.86 makes no undo step of a new curve by itself
        r.MarkTrackItemsDirty(r.GetMediaItem_Track(item), item)
      end,
      tip = "How the fade bends: 0 is even",
      is_faint = has_no_fade,
    })
  end

  local function fade_rows(items)
    return {
      fade_length_row(items, "region_fadein", "Fade In", "D_FADEINLEN"),
      fade_curve_row(items, "region_fadein", "Fade In", "D_FADEINLEN", "D_FADEINDIR"),
      fade_length_row(items, "region_fadeout", "Fade Out", "D_FADEOUTLEN"),
      fade_curve_row(items, "region_fadeout", "Fade Out", "D_FADEOUTLEN", "D_FADEOUTDIR"),
    }
  end

  -- ---------------- Which lines a region has ----------------
  -- The order of the lines in the panel. Dark 13 has groups, Classic one list and "More", as Logic had
  -- then. What a group is: settings.section() in reapertino_inspector_settings.lua. The ids are
  -- remembered by REAPER.

  local function details_group(items)
    return {
      id = "details",
      name = "Details",
      rows = {
        mute_row(items),
        loop_row(items),
        position_row(items),
        length_row(items),
        lock_row(items),
      },
    }
  end

  local function midi_groups_dark(items)
    return {
      {
        id = "general",
        name = "General",
        open = true,
        rows = {
          color_row(items),
          velocity_offset_row(items),
          delay_row(items),
          transpose_row(items),
        },
        more = { dynamics_row(items), gate_row(items), velocity_scale_row(items) },
      },
      {
        id = "quantize",
        name = "Quantize",
        rows = { quantize_row(items), swing_row(items), strength_row(items), range_row(items) },
      },
      details_group(items),
    }
  end

  local function midi_groups_classic(items)
    return {
      {
        id = "main",
        rows = {
          mute_row(items),
          loop_row(items),
          quantize_row(items),
          swing_row(items),
          transpose_row(items),
          velocity_offset_row(items),
        },
        more = {
          dynamics_row(items),
          gate_row(items),
          delay_row(items),
          strength_row(items),
          range_row(items),
          velocity_scale_row(items),
          color_row(items),
          position_row(items),
          length_row(items),
          lock_row(items),
        },
      },
    }
  end

  local function audio_groups_dark(items)
    return {
      {
        id = "general",
        name = "General",
        open = true,
        rows = {
          color_row(items),
          gain_row(items),
          transpose_row(items),
          fine_tune_row(items),
          reverse_row(items),
        },
      },
      { id = "fades", name = "Fades", rows = fade_rows(items) },
      details_group(items),
    }
  end

  local function audio_groups_classic(items)
    local more = fade_rows(items)
    more[#more + 1] = reverse_row(items)
    more[#more + 1] = color_row(items)
    more[#more + 1] = position_row(items)
    more[#more + 1] = length_row(items)
    more[#more + 1] = lock_row(items)
    return {
      {
        id = "main",
        rows = {
          mute_row(items),
          loop_row(items),
          transpose_row(items),
          fine_tune_row(items),
          gain_row(items),
        },
        more = more,
      },
    }
  end

  local function empty_groups(items)
    return {
      { id = "general", name = "General", open = true, rows = { color_row(items) } },
      {
        id = "details",
        name = "Details",
        rows = { mute_row(items), position_row(items), length_row(items), lock_row(items) },
      },
    }
  end

  local function mixed_groups(items)
    return {
      {
        id = "general",
        name = "General",
        open = true,
        rows = { color_row(items), transpose_row(items) },
      },
      details_group(items),
    }
  end

  local GROUPS = {
    midi = DARK and midi_groups_dark or midi_groups_classic,
    audio = DARK and audio_groups_dark or audio_groups_classic,
    empty = empty_groups,
    mixed = mixed_groups,
  }

  -- ---------------- The section ----------------
  local region = {}

  -- items: the selected regions
  function region.draw(items)
    local name, rename = "None selected", nil
    if #items == 1 then
      name = region_name(items[1])
    elseif #items > 1 then
      name = #items .. " selected"
    end
    if #items > 0 then
      rename = function()
        rename_regions(items)
      end
    end
    settings.heading("region", "Region:", name, settings.is_open("region", true), rename)
    -- a click on the heading may have changed it just now
    if not settings.is_open("region", true) then
      return
    end
    if #items == 0 then
      settings.message("Select a region to see its settings")
    else
      settings.section("region", GROUPS[kind_of(items)](items))
    end
    settings.section_end()
  end

  return region
end
