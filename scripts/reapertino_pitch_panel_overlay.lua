-- What lies over the picture of the Flex Pitch view: which notes are selected, the handles and the
-- numbers of the note under the mouse, messages, and the playhead. A part of
-- reapertino_panel_pitch.lua.
--
-- The playhead is drawn straight on the window: while the project plays, the finished page is only
-- copied where the line was.
local floor, max, min = math.floor, math.max, math.min

local WHITE, BLACK, DARK = { 255, 255, 255 }, { 0, 0, 0 }, { 24, 24, 26 }

-- gfx: the window itself, and the page of reapertino_ui.lua
local WINDOW, PAGE = -1, 2
-- gfx.clear: do not make the window black before drawing
local KEEP_WINDOW = -1

-- sizes in pixels at 100%
local HEAD = 5 -- the triangle of the playhead
local HEAD_ABOVE = 6 -- it hangs so far over the lower edge of the ruler
local MOST_TEXT_W = 460 -- of the text when nothing can be shown

return function(panel)
  local U, C, px = panel.ui, panel.ui.c, panel.ui.px
  local shared, size, round = panel.shared, panel.size, panel.round
  local listen, canvas = panel.Listen, panel.Canvas
  local picture, handles, card = panel.Picture, panel.Handles, panel.Card
  local overlay = {}

  -- ---------------- Notes ----------------
  -- a frame around a place in the picture
  local function outline(left, top, w, h, colour, alpha)
    local x, y, thick = size.x + left, size.y + top, max(1, px(1.25))
    U.rect(x + px(2), y - thick, w - px(4), thick, colour, alpha)
    U.rect(x + px(2), y + h, w - px(4), thick, colour, alpha)
    U.rect(x - thick, y + px(2), thick, h - px(4), colour, alpha)
    U.rect(x + w, y + px(2), thick, h - px(4), colour, alpha)
  end

  -- does it lie inside of the lanes? beside: so many pixels more
  local function is_in_lanes(box, beside)
    local bottom = size.lanes_y + size.lanes_h
    return box.y >= size.lanes_y - beside and box.y + box.h <= bottom + beside
  end

  local function draw_selected()
    for _, box in ipairs(picture.boxes) do
      if panel.selected[box.note] then
        local left, right = max(0, box.x), min(size.w, box.x + box.w)
        if is_in_lanes(box, 1) and right > left then
          outline(left, box.y, right - left, box.h, WHITE, 1)
        end
      end
    end
  end

  -- the box that selects notes
  local function draw_band()
    local drag = panel.drag
    if drag and drag.kind == "band" and drag.x2 then
      local left, right = max(0, min(drag.x, drag.x2)), min(size.w, max(drag.x, drag.x2))
      local top = max(size.lanes_y, min(drag.y, drag.y2))
      local bottom = min(size.foot_y, max(drag.y, drag.y2))
      local w, h = right - left, bottom - top
      U.rect(size.x + left, size.y + top, w, h, C.accent, 0.16)
      outline(left, top, w, h, C.accent, 0.7)
    end
  end

  local function draw_dot(x, y, diameter, colour)
    local left, top = size.x + round(x) - diameter // 2, size.y + round(y) - diameter // 2
    local edge = diameter + 2
    U.box(left - 1, top - 1, edge, edge, edge // 2, BLACK, 0.7)
    U.box(left, top, diameter, diameter, diameter // 2, colour)
  end

  -- While one is dragged the others are hidden. hovered: the handle under the mouse, or nil
  local function draw_handles(box, hovered)
    local drag = panel.drag
    local shown = handles.of(box)
    shown.box, shown.serial = box, panel.serial
    handles.shown = shown
    for _, handle in ipairs(shown) do
      local kind = handle.kind
      local is_on = drag and drag.kind == kind or hovered and hovered.kind == kind
      local is_hidden = drag and drag.kind ~= "move" and not is_on
      if not is_hidden and handle.x >= 0 and handle.x < size.w then
        draw_dot(handle.x, handle.y, px(is_on and 9 or 7), is_on and C.accent or WHITE)
      end
    end
  end

  local function draw_hover(box, handle)
    local drag = panel.drag
    if not panel.selected[box.note] then
      local left, right = max(0, box.x), min(size.w, box.x + box.w)
      outline(left, box.y, right - left, box.h, WHITE, 0.55)
    end
    if not drag or drag.number then
      draw_handles(box, handle)
    end
    card.draw(box)
    if handle and not drag then
      local tip = handle.tip .. ": drag up or down. Double-click: take it back"
      U.tip("h_" .. handle.kind, tip)
    end
  end

  -- ---------------- Messages ----------------
  local function draw_listening()
    local pending, percent = panel.pending, panel.percent
    local text, w = "Listening … " .. percent .. " %", px(190)
    if pending then
      text, w = text .. ", then " .. pending.name, px(270)
    end
    local x = size.x + (size.w - w) // 2
    local y = size.y + size.lanes_y + size.lanes_h // 2 - px(17)
    U.box(x, y, w, px(34), px(6), DARK, 0.92)
    U.text(text, x, y + px(2), w, px(20), 12, C.sq_text, "c")
    local bar_w = w - px(28)
    U.box(x + px(14), y + px(24), bar_w, px(3), px(1), C.sq_btn2)
    U.box(x + px(14), y + px(24), floor(bar_w * percent / 100), px(3), px(1), C.accent)
  end

  -- a sentence above the ruler. message: {text, answer = text of its button, fn}
  function overlay.draw_message(message)
    local x, y, h = size.side_w, size.bar_h, size.message_h
    local w, amber = U.w - x, C.sq_amber
    U.rect(x, y, w, h, panel.mix(amber, BLACK, 0.62))
    U.icon("i_info", x + px(8), y, px(16), h, 0.9)
    local answer = message.answer
    local button_w = answer and U.width(answer, 11) + px(22) or 0
    U.text(message.text, x + px(30), y, w - px(48) - button_w, h, 11, C.sq_text)
    if answer then
      local button_x = U.w - px(9) - button_w
      local button = { id = "answer", text = answer, w = button_w, fn = message.fn }
      shared.group(button_x, y + px(3), px(20), { button }, panel.mix(amber, BLACK, 0.25))
    end
  end

  -- instead of the picture: why there is none
  function overlay.draw_empty()
    local x, w, h = size.side_w, U.w - size.side_w, U.h - size.y
    U.rect(x, size.y, w, h, C.fx_back)
    local middle = size.y + h // 2
    if h > px(110) then
      U.icon("fx_notes", x, middle - px(46), w, px(30), 0.16)
    end
    local is_waiting = listen.is_waiting()
    local text = is_waiting and "Listening … " .. panel.percent .. " %" or panel.why
    local text_w = w - px(24)
    local lines = U.wrap(text, 12, min(px(MOST_TEXT_W), text_w), 3)
    for i, line in ipairs(lines) do
      local y = middle - px(4) + (i - 1) * px(18)
      U.text(line, x + px(12), y, text_w, px(20), 12, C.sq_dim, "c")
    end

    local entry, y, button_w = panel.entries[panel.shown], middle + px(6) + #lines * px(18), px(190)
    local has_room = y + px(24) < U.h and button_w < w
    if entry and entry.is_refused and not is_waiting and has_room then
      shared.group(x + (w - button_w) // 2, y, px(20), {
        {
          id = "alone",
          text = "It is one voice: show its notes",
          w = button_w,
          fn = listen.take_as_one_voice,
          tip = "For a voice in a room with much echo, which sounds like several. "
            .. "Look over the notes then: echo hides some and joins others",
        },
      })
    end
  end

  -- box: of the note under the mouse or in the hand, handle: under the mouse. Both can be nil
  function overlay.draw(box, handle)
    card.place = nil
    if not panel.current.is_ready then
      draw_listening()
      return
    end
    draw_selected()
    draw_band()
    handles.shown = nil
    if box and is_in_lanes(box, px(2)) then
      draw_hover(box, handle)
    end
  end

  -- ---------------- The playhead ----------------
  local drawn_at -- its x in the picture, or nil

  local function draw_playhead(x)
    if not x then
      return
    end
    local top = size.y + size.ruler_h - px(HEAD_ABOVE)
    local bottom = min(size.y + size.h, size.bottom or U.h)
    local left, thick = size.x + x, max(1, px(1))
    gfx.dest = WINDOW
    local function draw_line(from, to)
      if to > from then
        U.rect(left, from, thick, to - from, WHITE, 0.9)
      end
    end
    -- not over the numbers of a note
    local place = card.place
    if place and left + thick > place[1] and left < place[1] + place[3] then
      draw_line(top, place[2])
      draw_line(place[2] + place[4], bottom)
    else
      draw_line(top, bottom)
    end
    local n = px(HEAD)
    for i = 0, n - 1 do
      local w = max(thick, 2 * (n - i) - 2 + thick)
      U.rect(left - n + i + 1, top - n + i, w, 1, WHITE, 0.95)
    end
  end

  -- after the page was put on the window
  function overlay.draw_playhead()
    drawn_at = canvas.playhead_x()
    if not U.pop then
      draw_playhead(drawn_at)
    end
  end

  -- In each round: the finished page where the line was, and the line at its new place
  function overlay.follow_playhead()
    if U.dirty or not size.y or U.pop or U.w ~= gfx.w or U.h ~= gfx.h then
      return
    end
    local x = canvas.playhead_x()
    if x == drawn_at then
      return
    end
    gfx.dest = WINDOW
    gfx.a, gfx.mode = 1, 0
    -- or REAPER would make the window black first, and all had to be copied
    gfx.clear = KEEP_WINDOW
    if drawn_at then
      local beside = px(HEAD_ABOVE)
      local left = max(0, size.x + drawn_at - beside)
      local right = min(U.w, size.x + drawn_at + beside + px(1))
      local w, h = right - left, U.h - size.y
      gfx.blit(PAGE, 1, 0, left, size.y, w, h, left, size.y, w, h)
    end
    drawn_at = x
    draw_playhead(x)
  end

  return overlay
end
