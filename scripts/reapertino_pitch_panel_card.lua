-- The exact numbers of the note under the mouse, in a small box beside it. A part of
-- reapertino_panel_pitch.lua.
local max, min, abs = math.max, math.min, math.abs

local WHITE, EDGE, DARK = { 255, 255, 255 }, { 96, 96, 98 }, { 24, 24, 26 }

-- what is shown when the user has changed it: fields of a note, see reapertino_pitch_notes.lua
local FIELDS = {
  { "t0", "Beginning" },
  { "t1", "End" },
  { "vib", "Vibrato" },
  { "steady", "Steady" },
  { "gain", "Loudness" },
  { "form", "Formants" },
}

return function(panel)
  local U, E, C, px = panel.ui, panel.engine, panel.ui.c, panel.ui.px
  local size, round, picture = panel.size, panel.round, panel.Picture
  local M = U.mouse
  local card = {}

  -- where it is drawn: {x, y, w, h}, or nil
  card.place = nil

  local function in_cents(v)
    return ("%+d ct"):format(round((v or 0) * 100))
  end

  -- the value of a field as a text. nil: as sung
  local IN_WORDS = {
    t0 = in_cents,
    t1 = in_cents,
    vib = function(v)
      return ("%d %%"):format(round((v or 1) * 100))
    end,
    steady = function(v)
      return ("%d %%"):format(round(v or 0))
    end,
    gain = function(v)
      return ("%+.1f dB"):format(v or 0)
    end,
    form = function(v)
      return ("%+.1f st"):format(v or 0)
    end,
  }

  -- {name, value, colour of the value}
  local function lines_of(note)
    local set, drag = panel.current.doc.set, panel.drag
    local goal = set.on and E.goal(set, note) or note.p
    local is_moved = abs(goal - note.p) > 0.005
    local lines = {}
    if is_moved then
      lines[1] = { "Sung", E.name(note.p, true) }
    end
    local colour = picture.colour_of_offset(E.beside(set, note, true) * 100)
    lines[#lines + 1] = { is_moved and "Now" or "Pitch", E.name(goal, true), colour }
    for _, field in ipairs(FIELDS) do
      local kind, name = field[1], field[2]
      if note[kind] or drag and drag.kind == kind then
        lines[#lines + 1] = { name, IN_WORDS[kind](note[kind]) }
      end
    end
    return lines
  end

  -- beside the note, or below or above it where there is no room beside it
  local function find_place(box, w, h)
    local x = size.x + box.x + box.w + px(12)
    local y = size.y + box.y + box.h // 2 - h // 2
    if x + w > U.w - px(4) then
      x = size.x + box.x - px(12) - w
      if x < size.x + px(2) then
        x = max(size.x + px(2), min(U.w - w - px(4), M.x - w // 2))
        y = size.y + box.y + box.h + px(18)
        if y + h > size.bottom - px(4) then
          y = size.y + box.y - px(18) - h
        end
      end
    end
    return x, max(size.y + size.lanes_y + px(2), min(size.bottom - h - px(4), y))
  end

  -- box: of the note, see picture.boxes
  function card.draw(box)
    local lines, name_w, line_h, widest = lines_of(box.note), px(56), px(16), 0
    for _, line in ipairs(lines) do
      widest = max(widest, U.width(line[2], 11))
    end
    local w, h = widest + name_w + px(24), #lines * line_h + px(8)
    local x, y = find_place(box, w, h)
    U.box(x - 1, y - 1, w + 2, h + 2, px(6), EDGE)
    U.box(x, y, w, h, px(5), DARK)
    for i, line in ipairs(lines) do
      local line_y, value_w = y + px(4) + (i - 1) * line_h, w - name_w - px(18)
      U.text(line[1], x + px(10), line_y, name_w, line_h, 11, C.sq_dim)
      U.text(line[2], x + name_w + px(14), line_y, value_w, line_h, 11, line[3] or WHITE)
    end
    card.place = { x - 1, y - 1, w + 2, h + 2 }
  end

  return card
end
