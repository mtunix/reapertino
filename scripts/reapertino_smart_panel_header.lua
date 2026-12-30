-- Smart Controls, part of the panel: the bar above. Inspector, Track or Master, Compare, Controls or
-- EQ, the windows of the plug-ins. While learning it says what to do instead. Loaded by
-- reapertino_panel_smart.lua.
local r = reaper
local max, min = math.max, math.min

-- sizes in pixels at 100%
local HEADER_H, BUTTON_H, ICON_BUTTON_W = 32, 21, 28
local SIDE = 8
local NARROW_BELOW = 620 -- a window that is less wide gets smaller buttons
local COMPARE_FROM = 560 -- and from this width on there is room for Compare
local ANALYZER_FROM = 74 -- so much room at the right of the views is needed for the Analyzer
local CHOOSER_FROM = 48 -- and for the choice between several equalizers beside it. Without that room the
-- Analyzer is in its menu

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local C, M, px = U.c, U.mouse, U.px
  Panel.HEADER_H = HEADER_H

  -- a line of the header: all its buttons have the same y and height
  local function button_y()
    return (px(HEADER_H) - px(BUTTON_H)) // 2
  end
  local function button(id, x, w, text, look, tip, side)
    return Panel.button(id, x, button_y(), w, px(BUTTON_H), text, look, tip, side)
  end

  local function draw_inspector_button(x)
    local is_shown = Panel.inspector_open and Panel.view == "controls"
    local answer = button(
      "inspector",
      x,
      px(ICON_BUTTON_W),
      "sc_inspector",
      is_shown and "on" or nil,
      "Show or hide the Smart Control inspector"
    )
    if answer.click then
      -- the view "eq" has no inspector: the button goes back to the controls and shows it
      Panel.open_inspector(Panel.view == "eq" or not Panel.inspector_open)
      Panel.view = "controls"
      if not Panel.inspector_open then
        Panel.stop_learn()
      end
      U.dirty = true
    end
  end

  -- what to do now, where nothing is covered and nothing has to move
  local function draw_learn_text(x, w)
    local learn = Panel.learn
    local y, h = button_y(), px(BUTTON_H)
    local done_w = U.width("Done", 11) + px(24)
    local text_w = w - done_w - px(18)
    local text_size = U.width(learn.text, 11) > text_w and 10 or 11
    local lines = U.wrap(learn.text, text_size, text_w, 2)
    local has_two = #lines > 1
    if has_two then
      U.box(x, y - px(3), w, h + px(6), px(6), C.card)
    else
      U.box(x, y, w, h, px(6), C.card)
    end
    U.rect(x, y + px(3), px(2), h - px(6), learn.bad and C.latch or C.accent)
    if has_two then
      local line_h = px(13)
      for i, line in ipairs(lines) do
        local line_y = px(HEADER_H) // 2 - line_h + (i - 1) * line_h
        U.text(line, x + px(10), line_y, text_w, line_h, 10, C.text)
      end
    else
      U.text(lines[1] or "", x + px(10), y, text_w, h, 11, C.text)
    end
    local done = Panel.button(
      "done",
      x + w - done_w - px(2),
      y + px(2),
      done_w,
      h - px(4),
      "Done",
      "on",
      "End learning"
    )
    if done.click then
      Panel.stop_learn()
    end
  end

  -- shows the selected track or its second strip
  local function show_strip(second)
    Panel.show_second = second
    Panel.scroll = 0
  end

  local function open_strip_menu(x, y)
    local track = Panel.track
    if not track then
      return
    end
    local present = Panel.second_strip()
    local entries = {}
    for _, strip in ipairs(Panel.strips_behind(track)) do
      entries[#entries + 1] = {
        Panel.name_of(strip),
        function()
          Panel.second_of[track] = strip
          show_strip(true)
        end,
        on = strip == present,
      }
    end
    if #entries > 0 then
      U.menu(entries, x, y)
    end
  end

  -- Track | Master. -> x of the next button, or nil when a menu was opened
  local function draw_strip_buttons(x, is_narrow)
    local y, h = button_y(), px(BUTTON_H)
    local second = Panel.show_second
    local track_w = px(is_narrow and 48 or 76)
    local tip = "Controls of the selected track"
    if Panel.track then
      tip = tip .. ": " .. Panel.name_of(Panel.track)
    end
    local answer = button("track", x, track_w, "Track", not second and "on" or nil, tip, "left")
    if answer.click and second then
      second = false
      show_strip(false)
      U.dirty = true
    end

    local strip = Panel.second_strip()
    local name = strip and E.alive(strip) and Panel.name_of(strip) or "Master"
    local narrowest, widest = px(is_narrow and 48 or 72), px(is_narrow and 70 or 130)
    local name_w = max(narrowest, min(widest, U.width(name, 11) + px(20)))
    local arrows_w = px(20)
    local master_x = x + track_w
    local arrows_x = master_x + name_w
    answer = button(
      "master",
      master_x,
      name_w + arrows_w,
      "",
      second and "on" or nil,
      "Controls of a strip the track plays through. The arrows choose which one",
      "right"
    )
    local ink = second and C.on_text or C.b_text
    U.text(name, master_x + px(4), y, name_w - px(8), h, 11, ink, "c")
    if second then
      U.rect(arrows_x, y + px(4), px(1), h - px(8), C.on_text, 0.35)
    else
      U.rect(master_x, y + px(4), px(1), h - px(8), C.b_edge)
      U.rect(arrows_x, y + px(4), px(1), h - px(8), C.b_edge, 1)
    end
    local icon_w = U.size("updown")
    U.icon("updown", arrows_x + (arrows_w - icon_w) // 2, y, icon_w, h, 0.8)
    if answer.press and M.x >= arrows_x then
      M.held = nil
      open_strip_menu(master_x, y + h)
      return nil
    elseif answer.click and not second then
      show_strip(true)
      U.dirty = true
    end
    return arrows_x + px(28)
  end

  local function draw_compare_button(x, w)
    local strip = Panel.strip
    local state = ""
    if Panel.has_strip() and not Panel.frozen() then
      state = E.compare_state(strip, Panel.layout)
    end
    local look, tip = nil, "Hear the sound as it was before you turned the first control"
    if state == "" then
      look = "off"
    elseif state == "before" then
      look, tip = "on", "You hear the sound before your changes. Click for the changes"
    end
    if button("compare", x, w, "Compare", look, tip).click then
      if E.writing(strip) then
        U.say("Automation is written now. Stop first.", true)
      else
        Panel.let_go()
        E.compare(strip, Panel.layout)
        U.dirty = true
      end
    end
  end

  -- Controls | EQ
  local function draw_view_buttons(x, w)
    local function view_button(view, view_x, text, tip, side)
      local look = Panel.view == view and "on" or nil
      if button(view, view_x, w, text, look, tip, side).click then
        Panel.view = view
        U.dirty = true
      end
    end
    view_button("controls", x, "Controls", "Show the controls", "left")
    view_button("eq", x + w, "EQ", "Show the equalizer of this strip", "right")
  end

  -- name of an equalizer, with its number when there are several with this name
  local function equalizer_name(all, index)
    local name, count = all[index].name, 0
    for _, block in ipairs(all) do
      if block.name == name then
        count = count + 1
      end
    end
    if count > 1 then
      return name .. " " .. index
    end
    return name
  end

  -- the switch of the Analyzer, and which equalizer is shown when there are several. true: a menu
  -- was opened
  local function draw_equalizer_buttons(x, right)
    if Panel.view ~= "eq" then
      return false
    end
    local _, all, index = Panel.equalizers()
    local has_switch = right - x > px(ANALYZER_FROM + (#all > 1 and CHOOSER_FROM or 0))
    if has_switch then
      right = Panel.draw_analyzer_button(right, button_y(), px(BUTTON_H)) - px(8)
    end
    if #all < 2 then
      return false
    end
    local y, h, icon_w = button_y(), px(BUTTON_H), U.size("updown")
    local name = equalizer_name(all, index)
    local w = min(right - x, U.width(name, 11) + icon_w + px(22))
    local tip = "This strip has " .. #all .. " equalizers. Choose the one to see"
    local answer = button("which", x, w, "", nil, tip)
    U.text(name, x + px(8), y, w - icon_w - px(16), h, 11, C.b_text)
    U.icon("updown", x + w - icon_w - px(6), y, icon_w, h, 0.8)
    if not answer.press then
      return false
    end
    M.held = nil
    local entries = {}
    for i, block in ipairs(all) do
      entries[i] = {
        equalizer_name(all, i),
        function()
          Panel.let_go()
          Panel.eq_guid, Panel.eq_band = block.guid, nil
          U.dirty = true
        end,
        on = i == index,
      }
    end
    if not has_switch then
      entries[#entries + 1] = { "-" }
      entries[#entries + 1] =
        { "Analyzer", Panel.toggle_analyzer, on = Panel.has_analyzer() or false }
    end
    U.menu(entries, x, y + h)
    return true
  end

  -- everything between the inspector and the windows. right: where it must end. true: a menu was
  -- opened
  local function draw_middle(x, right)
    local is_narrow = U.w < px(NARROW_BELOW)
    x = draw_strip_buttons(x, is_narrow)
    if not x then
      return true
    end
    local compare_w, view_w = U.width("Compare", 11) + px(20), px(is_narrow and 58 or 76)
    local has_compare = U.w >= px(COMPARE_FROM)
    -- Controls | EQ stand in the middle of the window, if there is room
    local first_x = has_compare and x + compare_w + px(8) or x
    local view_x = min(max(first_x, (U.w - 2 * view_w) // 2), right - 2 * view_w)
    if has_compare then
      draw_compare_button(x, compare_w)
    end
    if view_x < x then
      return false -- no room at all
    end
    draw_view_buttons(view_x, view_w)
    return draw_equalizer_buttons(view_x + 2 * view_w + px(10), right)
  end

  -- a list of all plug-ins, to open and close their windows
  local function open_window_menu(x, y)
    local entries = {}
    for _, block in ipairs(Panel.layout.blocks) do
      entries[#entries + 1] = {
        block.name,
        function()
          Panel.toggle_window(block)
        end,
        on = r.TrackFX_GetFloatingWindow(Panel.strip, block.fx) ~= nil,
        off = block.state == "missing",
      }
    end
    U.menu(entries, x, y)
  end

  -- the plug-in whose window the button opens
  local function window_block()
    local equalizer = Panel.view == "eq" and Panel.equalizers()
    if equalizer then
      return equalizer
    end
    local control = Panel.selected_control()
    return control and control.block or Panel.layout.blocks[1]
  end

  local function draw_window_buttons(x)
    local block = window_block()
    local tip
    if block then
      tip = "Open or close the window of " .. block.name .. "\nRight-click: all plug-ins"
    end
    local w = px(ICON_BUTTON_W)
    local answer = button("window", x, w, "sc_window", not block and "off" or nil, tip)
    if answer.click then
      Panel.toggle_window(block)
    end
    if answer.right or answer.press and #Panel.layout.blocks > 1 and M.alt then
      M.held = nil
      open_window_menu(x, button_y() + px(BUTTON_H))
      return
    end
    answer = button(
      "chain",
      x + px(ICON_BUTTON_W + 6),
      w,
      "sc_chain",
      not Panel.strip and "off" or nil,
      "Open or close the FX chain of this strip"
    )
    if answer.click then
      Panel.toggle_chain()
    end
  end

  function Panel.draw_header()
    local h = px(HEADER_H)
    U.rect(0, 0, U.w, h, C.head)
    U.rect(0, h - px(1), U.w, px(1), C.line)
    draw_inspector_button(px(SIDE))
    local x = px(SIDE) + px(36)
    local windows_x = U.w - px(SIDE) - px(ICON_BUTTON_W) * 2 - px(6)
    local right = windows_x - px(8)
    if Panel.learn then
      draw_learn_text(x, right - x)
    elseif draw_middle(x, right) then
      return
    end
    draw_window_buttons(windows_x)
  end
end
