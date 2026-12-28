-- Smart Controls, part of the panel: the inspector at the left. The layout of the plug-in, the name
-- of the selected control, which parameters it turns and how far, and its hardware control. Loaded by
-- reapertino_panel_smart.lua.
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- sizes in pixels at 100%
local SIDE = 10 -- left and right of everything
local LINE_H = 22 -- a line with buttons or fields
local HEADING_H = 30
local MAPPING_H = 24 -- a line of the mapping
local WINDOW_ICON_W = 28 -- at the right end of a line of the mapping
local LABEL_W = 74 -- "Range Min:"

-- names of the curves 1, 2 and 3 of a control, see "curve" in reapertino_smart_sets.lua
local CURVE_NAMES = { "Even", "Fine", "Very Fine" }

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local C, M, px = U.c, U.mouse, U.px
  local clipboard -- the copied mapping: {maps, label, curve, kind}
  local scroll = 0 -- how far the inspector is scrolled

  local function ink(is_usable)
    return is_usable and C.text or C.off_text
  end

  -- a button that opens a menu, with arrows at its right end. -> the answer of U.hit
  local function menu_button(id, x, y, w, tip, is_usable, arrows_alpha)
    local h = px(LINE_H)
    local answer = {}
    if is_usable then
      answer = U.hit(id, x, y, w, h, tip)
    end
    U.box(x, y, w, h, px(5), C.b_button, is_usable and 1 or 0.6)
    if answer.over then
      U.box(x, y, w, h, px(5), C.hover, 0.08)
    end
    local arrows_w = U.size("updown")
    U.icon("updown", x + w - arrows_w - px(7), y, arrows_w, h, arrows_alpha)
    return answer
  end

  -- a thin line over the whole width. -> y below it
  local function draw_divider(y, w)
    U.rect(0, y, w, px(1), C.line)
    return y + px(1)
  end

  -- ---------------- Copying a mapping ----------------

  local function copy_mapping(control)
    local copied = {}
    for _, target in ipairs(control.maps) do
      if target.f and target.p then
        copied[#copied + 1] = {
          key = target.f.key,
          ident = target.ident,
          name = target.name,
          nth = target.nth,
          lo = target.lo,
          hi = target.hi,
          def = target.def,
        }
      end
    end
    clipboard = {
      maps = copied,
      label = control.label,
      curve = control.curve,
      kind = control.kind ~= "knob" and control.kind or nil,
    }
  end

  -- a plug-in of this kind on the strip: that of the control if it is one, else the first one
  local function plugin_with_key(key, control)
    if control.block.key == key then
      return control.block.f
    end
    for _, block in ipairs(Panel.layout.blocks) do
      if block.key == key then
        return block.f
      end
    end
  end

  local function paste_mapping(control)
    local targets, lost = {}, 0
    for _, copied in ipairs(clipboard.maps) do
      local plugin = plugin_with_key(copied.key, control)
      local param = plugin and E.find(Panel.strip, plugin, copied)
      if param then
        local target = E.target(Panel.strip, control.block, plugin, param)
        target.lo, target.hi, target.def = copied.lo, copied.hi, copied.def
        targets[#targets + 1] = target
      else
        lost = lost + 1
      end
    end
    if #targets == 0 then
      U.say("This track has no plug-in with that parameter.", true)
      return
    end
    Panel.edit(control, "Paste mappings to " .. control.label, function(kept)
      kept.maps, kept.label, kept.live = targets, clipboard.label, nil
      kept.curve, kept.kind = clipboard.curve, clipboard.kind
    end)
    if lost == 1 then
      U.say("One parameter is not on this track and was left out.")
    elseif lost > 1 then
      U.say(lost .. " parameters are not on this track and were left out.")
    end
  end

  -- ---------------- The menu of the mapping ----------------

  local function delete_target(control)
    local k = Panel.mapping_row
    Panel.mapping_row = max(1, k - 1)
    Panel.edit(control, "Delete mapping of " .. control.label, function(kept)
      table.remove(kept.maps, k)
    end)
  end

  -- by: -1 up, 1 down
  local function move_target(control, by)
    local k = Panel.mapping_row
    Panel.mapping_row = k + by
    Panel.edit(control, "Move mapping of " .. control.label, function(kept)
      table.insert(kept.maps, k + by, table.remove(kept.maps, k))
    end)
  end

  local function open_mapping_menu(control, x, y)
    local row = Panel.mapping_row
    local has_target = control.maps[row] ~= nil
    local is_full = #control.maps >= E.MAX_TARGETS or not control.main
    U.menu({
      {
        "Add Mapping…",
        function()
          Panel.choose_target(control, #control.maps + 1)
        end,
        off = is_full,
      },
      {
        "Add Mapping by Learning",
        function()
          Panel.mapping_row = #control.maps + 1
          Panel.start_learn()
        end,
        off = is_full,
      },
      {
        "Choose Parameter…",
        function()
          Panel.choose_target(control, Panel.mapping_row)
        end,
      },
      {
        "Delete Mapping",
        function()
          delete_target(control)
        end,
        off = not has_target,
      },
      { "-" },
      {
        "Move Up",
        function()
          move_target(control, -1)
        end,
        off = not has_target or row < 2,
      },
      {
        "Move Down",
        function()
          move_target(control, 1)
        end,
        off = not has_target or row >= #control.maps,
      },
      { "-" },
      {
        "Copy All Mappings",
        function()
          copy_mapping(control)
        end,
        off = not control.main,
      },
      {
        "Paste Mappings",
        function()
          paste_mapping(control)
        end,
        off = not clipboard,
      },
    }, x, y)
  end

  -- ---------------- The parts from top to bottom ----------------
  -- Each one gets the y where it begins and returns the y where the next one begins, or nil when a
  -- menu was opened: then the rest is drawn in the next round

  -- the plug-in and where its layout comes from
  local function draw_layout_button(y, w, block)
    local x, button_w, h = px(SIDE), w - 2 * px(SIDE), px(LINE_H)
    -- it lights up without a plug-in as well
    local answer = menu_button(
      "i_layout",
      x,
      y,
      button_w,
      "The controls of this plug-in: add some, save them as your standard, go back",
      true,
      0.75
    )
    local arrows_w = U.size("updown")
    local source = block and Panel.SOURCE_NAMES[block.source] or ""
    local source_w = U.width(source, 11)
    local name = block and block.short or "No plug-in"
    local name_w = button_w - px(34) - source_w - arrows_w
    U.text(name, x + px(9), y, name_w, h, 11, block and C.text or C.dim)
    local source_x = x + button_w - arrows_w - px(14) - source_w
    U.text(source, source_x, y, source_w + 2, h, 11, C.dim)
    if answer.press and block then
      M.held = nil
      local entries = Panel.layout_entries(block)
      table.remove(entries, 1) -- the source, which stands on the button
      U.menu(entries, x, y + h)
      return nil
    end
    return y + h + px(6)
  end

  local function draw_name_field(y, w, control)
    local x, field_w, h = px(SIDE), w - 2 * px(SIDE), px(LINE_H)
    U.box(x, y, field_w, h, px(5), C.entry)
    local answer = {}
    if control then
      answer = U.hit("i_name", x, y, field_w, h, "Name of the control: click to type")
    end
    if not U.typing("i_name", x + px(9), y, field_w - px(18), h, 11, C.text) then
      local text = control and control.label or "No control is chosen"
      U.text(text, x + px(9), y, field_w - px(18), h, 11, control and C.text or C.faint)
    end
    if answer.click and not U.edit then
      Panel.rename(control, "i_name")
    end
    return y + h + px(8)
  end

  -- the width of the buttons "Learn"
  local function learn_button_w()
    return U.width("Learn", 11) + px(20)
  end

  -- "Parameter Mapping", the buttons Learn and more. block: learns when no control is selected
  local function draw_mapping_heading(y, w, control, block)
    local h, button_h = px(HEADING_H), px(LINE_H)
    local button_y = y + (h - button_h) // 2
    local learn_w = learn_button_w()
    local learn_x = w - px(SIDE) - learn_w
    U.text("Parameter Mapping", px(SIDE), y, learn_x - px(SIDE) - px(50), h, 12, C.text)

    local look = nil
    if Panel.learn then
      look = "on"
    elseif not Panel.strip then
      look = "off"
    end
    local answer = Panel.button(
      "i_learn",
      learn_x,
      button_y,
      learn_w,
      button_h,
      "Learn",
      look,
      "Move a parameter in the window of the plug-in, and the chosen control turns it"
    )
    if answer.click then
      if Panel.learn then
        Panel.stop_learn()
      elseif control then
        Panel.start_learn()
      else
        Panel.start_learn(block)
      end
    end

    local more_x = learn_x - px(42)
    answer = Panel.button(
      "i_more",
      more_x,
      button_y,
      px(36),
      button_h,
      "",
      not control and "off" or nil,
      "Add, delete, copy and paste mappings"
    )
    U.icon("b_dots", more_x + px(5), y, px(13), h, control and 0.9 or 0.3)
    U.icon("b_chev", more_x + px(22), y, px(9), h, control and 0.7 or 0.2)
    if answer.press then
      M.held = nil
      open_mapping_menu(control, more_x, button_y + button_h)
      return nil
    end
    return y + h
  end

  local function target_name(control, target)
    if not target then
      return "Unmapped"
    end
    local name = target.name
    if target.p then
      name = E.scan(Panel.strip, target.f).name[target.p]
    end
    name = E.tidy(name)
    if target.f and target.f.guid ~= control.block.guid then
      name = name .. " (" .. target.f.name .. ")"
    end
    if not target.p and (not target.f or E.is_online(target.f)) then
      name = name .. " (not found)"
    end
    return name
  end

  -- line k of the mapping. target: nil for an empty line
  local function draw_target(y, w, control, target, k)
    local h, icon_w, arrows_w = px(MAPPING_H), px(WINDOW_ICON_W), U.size("updown")
    local icon_x = w - icon_w - px(4)
    local color = k % 2 == 0 and C.row_a or C.box
    if control and k == Panel.mapping_row then
      color = C.group
    end
    U.rect(0, y, w, h, color)

    local window, answer = {}, {}
    if target and target.f then
      window = U.hit("i_win" .. k, icon_x, y, icon_w, h, "Open the window of " .. target.f.name)
    end
    if control then
      answer = U.hit("i_map" .. k, 0, y, icon_x, h, "Click to choose another parameter")
    end
    local name_w = w - px(SIDE) - icon_w - arrows_w - px(16)
    U.text(target_name(control, target), px(SIDE), y, name_w, h, 11, target and C.text or C.dim)
    if control then
      U.icon("updown", w - icon_w - arrows_w - px(8), y, arrows_w, h, answer.over and 0.95 or 0.6)
    end
    local window_alpha = 0.2
    if target then
      window_alpha = window.over and 1 or 0.65
    end
    U.icon("sc_window", icon_x, y, icon_w, h, window_alpha)

    if window.click then
      Panel.toggle_window(target.f)
    end
    if answer.press then
      M.held = nil
      -- the first click selects the line, a click on the arrows opens the list at once
      local opens_list = Panel.mapping_row == k
        or not target
        or M.x > w - icon_w - arrows_w - px(16)
      Panel.mapping_row = k
      U.dirty = true
      if opens_list then
        Panel.choose_target(control, k)
      end
    end
  end

  local function draw_mapping(y, w, control)
    local targets = control and control.maps or {}
    local row = Panel.mapping_row
    -- while learning, the line below the last one can be selected: a new parameter goes there
    local last_row = #targets
    if Panel.learn then
      last_row = last_row + 1
    end
    row = max(1, min(row, last_row))
    Panel.mapping_row = row
    for k = 1, max(1, #targets, row) do
      draw_target(y, w, control, targets[k], k)
      y = y + px(MAPPING_H)
    end
    return y + px(8)
  end

  -- keeps the value of one end ("lo" or "hi") of the selected target
  local function set_end(control, which, value)
    if not Panel.ready(control.block) then
      return
    end
    local k = Panel.mapping_row
    Panel.edit(control, "Range of " .. control.label, function(kept)
      if abs(kept.maps[k][which] - value) < 1e-9 then
        return false
      end
      kept.maps[k][which] = value
    end)
  end

  local function type_end(id, control, target, which, value)
    local function text_of_value()
      return E.text(Panel.strip, target.f.fx, target.p, value)
    end
    U.type(id, text_of_value(), function(text)
      if not E.there(Panel.strip, target.f) or text == text_of_value() then
        return
      end
      local typed = E.value_of(Panel.strip, target.f.fx, target.p, text)
      if typed then
        set_end(control, which, typed)
      else
        U.say("“" .. text .. "” is not a value of this parameter.", true)
      end
    end)
  end

  -- the field for one end of the range. target: nil when there is nothing to change
  local function draw_end(id, x, y, w, control, target, which)
    local h = px(LINE_H)
    local drag = Panel.range_drag
    local value, answer = 0, {}
    if target then
      value = target[which]
      if drag and drag.id == id then
        value = drag.value
      end
      answer = U.hit(
        id,
        x,
        y,
        w,
        h,
        "Where the parameter stands at this end of the control.\nDrag, double-click to type, Alt-click for the whole range"
      )
    end
    U.box(x, y, w, h, px(5), C.entry)
    if answer.over or answer.held then
      U.box(x, y, w, h, px(5), C.hover, 0.05)
    end
    if not U.typing(id, x + px(6), y, w - px(12), h, 11, C.text, "r") and target then
      local text = E.text(Panel.strip, target.f.fx, target.p, value)
      U.text(text, x + px(4), y, w - px(10), h, 11, C.text, "r")
    end

    if answer.press and M.alt then
      M.held = nil
      local is_inverted = target.lo > target.hi
      local is_lower_end = (which == "lo") ~= is_inverted
      set_end(control, which, is_lower_end and 0 or 1)
    elseif answer.double then
      M.held = nil
      type_end(id, control, target, which, value)
    elseif answer.press then
      Panel.range_drag = { id = id, value = value, from = value, y = M.y }
    elseif answer.held and answer.moved and drag and drag.id == id then
      drag.value = max(0, min(1, Panel.dragged_place(drag.from, drag.y, Panel.is_fine())))
      U.dirty = true
    end
    drag = Panel.range_drag
    if answer.release and drag then
      Panel.range_drag = nil
      if drag.value ~= drag.from then
        set_end(control, which, drag.value)
      end
    end
  end

  -- target: the selected one, nil when it cannot be used
  local function draw_range(y, w, control, target)
    local h, label_w = px(LINE_H), px(LABEL_W)
    local field_w = (w - 2 * px(SIDE) - label_w - px(38)) // 2
    local low_x, high_x = px(SIDE) + label_w, w - px(SIDE) - field_w
    U.text("Range Min:", 0, y, low_x - px(8), h, 11, ink(target), "r")
    draw_end("i_lo", low_x, y, field_w, control, target, "lo")
    U.text("Max:", low_x + field_w, y, px(32), h, 11, ink(target), "r")
    draw_end("i_hi", high_x, y, field_w, control, target, "hi")
    return y + h + px(8)
  end

  local function draw_invert_box(x, y, control, target)
    local h, box = px(LINE_H), px(14)
    local box_y = y + (h - box) // 2
    local is_inverted = target and target.lo > target.hi
    local answer = {}
    if target then
      answer = U.hit("i_invert", x - px(4), y, px(24), h, "Turn the parameter the other way round")
    end
    local color = is_inverted and C.accent or C.b_button
    U.box(x, box_y, box, box, px(3.5), color, target and 1 or 0.6)
    if answer.over then
      U.box(x, box_y, box, box, px(3.5), C.hover, 0.1)
    end
    if is_inverted then
      U.icon("check", x, box_y, box, box)
    end
    if answer.click then
      local k = Panel.mapping_row
      Panel.edit(control, "Invert " .. control.label, function(kept)
        local kept_target = kept.maps[k]
        kept_target.lo, kept_target.hi = kept_target.hi, kept_target.lo
      end)
    end
  end

  local function open_curve_menu(control, x, y)
    local entries = {}
    for curve, name in ipairs(CURVE_NAMES) do
      entries[curve] = {
        name,
        function()
          Panel.edit(control, "Scaling of " .. control.label, function(kept)
            if kept.curve == curve then
              return false
            end
            kept.curve = curve
          end)
        end,
        on = floor(control.curve + 0.5) == curve,
      }
    end
    U.menu(entries, x, y)
  end

  local function draw_invert_and_curve(y, w, control, target)
    local h = px(LINE_H)
    local box_x = px(SIDE) + px(LABEL_W)
    U.text("Invert:", 0, y, box_x - px(8), h, 11, ink(target), "r")
    draw_invert_box(box_x, y, control, target)

    local has_curve = control and control.main
    local label_x = box_x + px(20)
    local x = label_x + px(72)
    local button_w = w - px(SIDE) - x
    U.text("Scaling:", label_x, y, px(66), h, 11, ink(has_curve), "r")
    local answer = menu_button(
      "i_curve",
      x,
      y,
      button_w,
      "How the way of the knob is shared out: fine gives more room to the low values",
      has_curve,
      has_curve and 0.75 or 0.25
    )
    if has_curve then
      local name = CURVE_NAMES[max(1, min(#CURVE_NAMES, floor(control.curve + 0.5)))]
      local name_w = button_w - px(16) - U.size("updown") - px(8)
      U.text(name, x + px(8), y, name_w, h, 11, C.text)
    end
    if answer.press then
      M.held = nil
      open_curve_menu(control, x, y + h)
      return nil
    end
    return y + h + px(8)
  end

  local function draw_hardware(y, w, control)
    local heading_h, button_h, text_h = px(HEADING_H), px(LINE_H), px(20)
    local learn_w = learn_button_w()
    local text_w = w - 2 * px(SIDE)
    U.text("External Assignment", px(SIDE), y, text_w - learn_w - px(8), heading_h, 12, C.text)
    local learn = Panel.button(
      "i_hard",
      w - px(SIDE) - learn_w,
      y + (heading_h - button_h) // 2,
      learn_w,
      button_h,
      "Learn",
      not (control and control.main) and "off" or nil,
      "Turn this parameter with a knob of your keyboard or controller: opens REAPER's MIDI Learn"
    )
    if learn.click then
      Panel.assign_hardware(control)
    end
    y = y + heading_h

    local assigned = control and Panel.hardware_text(control)
    if not assigned then
      U.text("No hardware control", px(SIDE), y, text_w, text_h, 11, C.faint)
    else
      U.text(assigned, px(SIDE), y, text_w - px(24), text_h, 11, C.text)
      local cross_x = w - px(SIDE) - px(16)
      local cross = U.hit("i_soft", cross_x, y, px(16), text_h, "Remove the assignment")
      U.icon("cross", cross_x, y, px(16), text_h, cross.over and 1 or 0.7)
      if cross.click and Panel.ready(control.block) then
        Panel.remove_hardware(control)
      end
    end
    return y + text_h + px(8)
  end

  -- all parts. -> y below the last one, or nil when a menu was opened
  local function draw_parts(y, w)
    local control = Panel.selected_control()
    local block = control and control.block or Panel.layout.blocks[1]
    y = draw_layout_button(y + px(8), w, block)
    if not y then
      return nil
    end
    y = draw_name_field(y, w, control)
    y = draw_divider(y, w)
    y = draw_mapping_heading(y, w, control, block)
    if not y then
      return nil
    end
    y = draw_mapping(y, w, control)
    local target = control and control.maps[Panel.mapping_row]
    if not (target and target.p and E.there(Panel.strip, target.f)) then
      target = nil
    end
    y = draw_range(y, w, control, target)
    y = draw_invert_and_curve(y, w, control, target)
    if not y then
      return nil
    end
    y = draw_divider(y, w)
    return draw_hardware(y, w, control)
  end

  -- ---------------- The inspector ----------------

  -- the scroll bar and the mouse beside all parts. hidden_h: how much of the inspector is not seen
  local function use_page(y, w, h, hidden_h)
    if scroll > hidden_h then
      scroll = hidden_h
      U.dirty = true
    end
    if hidden_h > 0 then
      Panel.scroll_thumb(w, y, h, scroll, h, h + hidden_h)
    end
    if U.inside(0, y, w, h) then
      if M.wheel ~= 0 then
        scroll = max(0, min(hidden_h, scroll - U.take_wheel() * U.k // 3))
        U.dirty = true
      end
      -- the mouse does not reach what lies behind
      if M.pressed or M.right then
        M.taken = true
      end
    end
  end

  -- at the left edge of the panel, from y on
  function Panel.draw_inspector(y, w, h)
    U.rect(0, y, w, h, C.panel)
    U.rect(w - px(1), y, px(1), h, C.line)
    U.clip(0, y, w, h)
    local bottom = draw_parts(y - scroll, w)
    if bottom then
      use_page(y, w, h, max(0, bottom + scroll - y - h))
    end
    U.clip()
  end
end
