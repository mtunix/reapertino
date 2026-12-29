-- The settings at the left of the Flex Pitch view: the scale and the sliders for all notes, and below
-- them those for the selected notes. A part of reapertino_panel_pitch.lua.
local max, min, abs = math.max, math.min, math.abs

local WHITE = { 255, 255, 255 }
local FINE = 0.1 -- with Shift the mouse does only so much
-- pixels at 100%
local LABEL_W, VALUE_W = 74, 46
local MARGIN = 12 -- at the left and the right
local MOST_PICTURE_H, HINT_H = 150, 20
-- the notes must sound so clearly like a scale that the hint names it, 0 to 1
local SURE_ENOUGH = 0.5

return function(panel)
  local U, E, C, px = panel.ui, panel.engine, panel.ui.c, panel.ui.px
  local M = U.mouse
  local shared, size, round = panel.shared, panel.size, panel.round
  local listen, changes, run = panel.Listen, panel.Changes, panel.Commands
  local menus, bar, tuning = panel.Menus, panel.Bar, panel.Tuning
  local settings = {}

  -- ---------------- A line with a slider ----------------
  -- line: a table with
  --   id, label, tip
  --   low, high        the ends of the slider
  --   normal           what an Alt-click brings
  --   get()            the value now
  --   put(set, notes, value)  see fn of changes.preview
  --   name             of the undo step
  --   is_wide          it is for all selected regions
  --   show(value)      as a text
  --   is_off           there is nothing to change

  -- shows what this value does. False: it is not possible now
  local function put_value(line, value)
    if not panel.work and not changes.begin(line.name, line.is_wide) then
      return false
    end
    changes.preview(function(set, notes)
      line.put(set, notes, value)
    end)
    return true
  end

  local function put_and_write(line, value)
    changes.flush()
    if put_value(line, value) then
      changes.commit()
    end
  end

  local function use_slider(line, x, y, w, h)
    local value, range = line.get(), line.high - line.low
    local answer = U.hit("s_" .. line.id, x - px(6), y, w + px(12), h, line.tip)
    if answer.press and M.alt then
      put_and_write(line, line.normal)
      M.held = nil
    elseif answer.press then
      -- the knob stays where it was taken. A click beside it brings it there
      local knob = x + (value - line.low) * w / range
      changes.flush()
      local place = abs(M.x - knob) <= px(6) and knob or M.x
      panel.drag = { kind = "slider", id = line.id, place = place, x = M.x }
    end
    local drag = panel.drag
    if answer.held and drag and drag.id == line.id then
      drag.place = drag.place + (M.x - drag.x) * (M.shift and FINE or 1)
      drag.x = M.x
      local new = round(line.low + (drag.place - x) * range / w)
      new = max(line.low, min(line.high, new))
      if new ~= round(value) then
        put_value(line, new)
      end
    end
  end

  -- what was typed: a comma is good as well, and "50 %"
  local function typed(line, text)
    local value = tonumber((text:gsub("[^%d,.-]", ""):gsub(",", ".")))
    if value and panel.current then
      put_and_write(line, max(line.low, min(line.high, value)))
    end
  end

  local function draw_value(line, x, y, w, h, is_off)
    local id, value = "t_" .. line.id, line.get()
    if U.typing(id, x + px(4), y, w - px(6), h, 11, C.sq_text, "r") then
      return
    end
    local answer = is_off and {} or U.hit(id, x, y, w, h, "Double-click to type")
    local ink = answer.over and WHITE or C.sq_text
    U.text(line.show(value), x, y, w - px(2), h, 11, ink, "r", is_off and 0.6 or 1)
    if answer.double then
      U.type(id, ("%.4g"):format(value), function(text)
        typed(line, text)
      end)
    end
  end

  local function draw_line(line, x, y, w, h)
    local is_off = line.is_off or not panel.is_ready() or line.is_wide and listen.is_waiting()
    local label_w, value_w = px(LABEL_W), px(VALUE_W)
    local slider_x, slider_w = x + label_w + px(5), w - label_w - value_w - px(10)
    U.text(line.label, x, y, label_w, h, 11, C.sq_text, nil, is_off and 0.6 or 1)
    if not is_off then
      use_slider(line, slider_x, y, slider_w, h)
    end
    local part = (line.get() - line.low) / (line.high - line.low)
    shared.slider(slider_x, y, slider_w, h, part, is_off)
    draw_value(line, x + w - value_w, y, value_w, h, is_off)
  end

  local function in_percent(v)
    return round(v) .. " %"
  end

  -- ---------------- The lines ----------------
  -- set: the settings when the pass began
  local function correct_line(set)
    return {
      id = "correct",
      label = "Correct",
      tip = "How far all notes go to their pitch. Notes you moved by hand stay. Alt-click: 0 %",
      low = 0,
      high = 100,
      normal = 0,
      get = function()
        return set.correct
      end,
      put = function(new_set, _, value)
        new_set.correct = value
        if value > 0 and new_set == panel.current.doc.set then
          panel.current.amount = value
        end
      end,
      name = "Correct pitch",
      is_wide = true,
      show = in_percent,
    }
  end

  local STEADY = {
    id = "steady",
    label = "Steady",
    tip = "Takes out how all notes wander and waver. A regular vibrato stays. "
      .. "The more, the more robotic. Alt-click: 0 %",
    low = 0,
    high = 100,
    normal = 0,
    get = function()
      return panel.current.doc.set.steady
    end,
    put = function(set, _, value)
      set.steady = value
      if set == panel.current.doc.set then
        panel.current.calm = value
      end
    end,
    name = "Steady pitch",
    is_wide = true,
    show = in_percent,
  }

  -- the first selected note, or nil
  local function first_selected()
    local notes = panel.current.notes
    return notes and notes[changes.selected_notes()[1] or 0]
  end

  -- a field of the selected notes. sung: its value as long as nobody has changed it, factor: so many
  -- times larger it is on the slider
  local function get_field(field, sung, factor)
    return function()
      local note = first_selected()
      return (note and note[field] or sung) * factor
    end
  end

  local function put_field(field, factor)
    return function(_, notes, value)
      for i in pairs(panel.work.picked) do
        E.change(notes[i], field, value / factor)
      end
    end
  end

  -- for the selected notes
  local AS_ALL_OTHERS = -1
  local NOTE_LINES = {
    {
      id = "vib",
      label = "Vibrato",
      tip = "More or less of the vibrato. Alt-click: as sung",
      low = 0,
      high = 200,
      normal = 100,
      get = get_field("vib", 1, 100),
      put = put_field("vib", 100),
      name = "Vibrato",
      show = in_percent,
    },
    {
      id = "calm",
      label = "Steady",
      tip = "How much these notes are calmed. Alt-click: as all others",
      low = 0,
      high = 100,
      normal = AS_ALL_OTHERS,
      get = function()
        local set, note = panel.current.doc.set, first_selected()
        return note and E.steady(set, note) or set.steady
      end,
      put = function(_, notes, value)
        for i in pairs(panel.work.picked) do
          if value == AS_ALL_OTHERS then
            notes[i].steady = nil
          else
            E.change(notes[i], "steady", value)
          end
        end
      end,
      name = "Steady notes",
      show = in_percent,
    },
    {
      id = "gain",
      label = "Loudness",
      tip = "Alt-click: as sung",
      low = -24,
      high = 12,
      normal = 0,
      get = get_field("gain", 0, 1),
      put = put_field("gain", 1),
      name = "Loudness",
      show = function(v)
        return ("%.3g dB"):format(v)
      end,
    },
    {
      id = "form",
      label = "Formants",
      tip = "A bigger or a smaller voice, on the same note. Alt-click: as sung",
      low = -12,
      high = 12,
      normal = 0,
      get = get_field("form", 0, 1),
      put = put_field("form", 1),
      name = "Formants",
      show = function(v)
        return ("%.3g st"):format(v)
      end,
    },
  }

  -- ---------------- The parts from top to bottom ----------------
  -- the name of the region, and in a narrow window which one of several it is
  local function draw_name(x, y, w)
    local current, h = panel.current, px(20)
    local has_switch = #panel.entries > 1 and not bar.has_switch()
    U.box(x, y + px(2), px(4), px(16), px(2), current.ink)
    local text_x = x + px(11)
    local text_w = w - px(11) - (has_switch and bar.switch_width() or 0)
    U.text(current.name, text_x, y, text_w, h, 12, C.sq_text)
    if has_switch then
      bar.draw_switch(text_x + text_w, y, h)
    end
  end

  -- "C Major", "All Notes"
  local function scale_name(set)
    if set.scale == "chromatic" then
      return "All Notes"
    end
    for _, scale in ipairs(E.SCALES) do
      if scale[1] == set.scale then
        return E.NAMES[set.root] .. " " .. scale[2]
      end
    end
  end

  local function draw_scale(x, y, w, h)
    local field_x = x + px(LABEL_W) + px(3)
    local field_h = min(h - px(3), px(20))
    U.text("Scale", x, y, px(LABEL_W), h, 11, C.sq_text)
    shared.pop(
      "scale",
      field_x,
      y + (h - field_h) // 2,
      x + w - field_x,
      field_h,
      scale_name(panel.current.doc.set),
      menus.open_scale,
      "The notes that are allowed",
      { off = not panel.current.is_ready or listen.is_waiting(), back = C.sq_side_box }
    )
  end

  -- "No note selected", or which one it is and where it lies
  local function draw_note_name(x, y, w, h, numbers)
    local set, note = panel.current.doc.set, first_selected()
    local text = "Note"
    if #numbers == 0 then
      text = "No note selected"
    elseif #numbers > 1 then
      text = #numbers .. " notes"
    end
    U.text(text, x, y, w // 2, h, 11, C.sq_text, nil, note and 1 or 0.6)
    if #numbers == 1 then
      local pitch = set.on and E.goal(set, note) or note.p
      U.text(E.name(pitch, true), x + w // 2, y, w - w // 2 - px(2), h, 11, C.sq_text, "r")
    end
  end

  -- "All 23 cents flat", without "All"
  local function tuning_in_words()
    local cents = run.tuning_of(panel.current)
    return abs(cents) .. " cents " .. (panel.current.tune > 0 and "sharp" or "flat")
  end

  -- a button that offers what would fit better: the scale of these notes, or the tuning of the singer
  local function draw_hint(x, y, w, h)
    local current = panel.current
    if not current.is_ready then
      return
    end
    local set, key = current.doc.set, current.key
    local has_tuning = run.tuning_of(current) ~= 0
    local button = { id = "hint", w = w, off = listen.is_waiting() }
    if key and key.sure > SURE_ENOUGH and set.scale == "chromatic" then
      button.text = "Sounds like " .. E.NAMES[key.root] .. " " .. key.scale .. ": use it"
      button.fn = run.use_found_key
      button.tip = "Click, and notes are only moved to those of this scale"
      if has_tuning then
        button.tip = button.tip .. ". It also allows for " .. tuning_in_words()
      end
    elseif has_tuning and set.tune == 0 then
      button.text = "All " .. tuning_in_words() .. ": allow for it"
      button.fn = run.toggle_tuning
      button.tip = "Click, and each note goes to the one that was meant, "
        .. "not to the one that happens to be nearest"
    else
      return
    end
    shared.group(x, y, h, { button })
  end

  -- ---------------- All of it ----------------
  function settings.draw()
    local x, y, w = px(MARGIN), size.bar_h, size.side_w - 2 * px(MARGIN)
    U.rect(0, y, size.side_w, U.h - y, C.sq_side)
    U.rect(size.side_w - 1, y, 1, U.h - y, C.sq_side_edge)
    if not panel.current then
      return
    end
    y = y + px(8)
    draw_name(x, y, w)
    y = y + px(25)
    local h = size.line_h
    draw_scale(x, y, w, h)
    y = y + h
    draw_line(correct_line(panel.current.doc.set), x, y, w, h)
    y = y + h
    draw_line(STEADY, x, y, w, h)
    y = y + h

    local numbers = changes.selected_notes()
    U.rect(x, y + px(3), w, 1, C.sq_side_edge)
    y = y + px(6)
    draw_note_name(x, y, w, h, numbers)
    y = y + h
    for _, line in ipairs(NOTE_LINES) do
      line.is_off = #numbers == 0
      draw_line(line, x, y, w, h)
      y = y + h
    end

    y = y + px(6)
    local room = U.h - y - px(9)
    if size.has_tuning then
      local picture_h = min(px(MOST_PICTURE_H), size.has_hint and room - px(24) or room)
      tuning.draw(x, y, w, picture_h)
      y = y + picture_h + px(4)
    end
    if size.has_hint then
      draw_hint(x, y, w, px(HINT_H))
    end
  end

  return settings
end
