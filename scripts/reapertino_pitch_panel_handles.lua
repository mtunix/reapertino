-- The six handles of a note in the Flex Pitch view, as in Logic: above it the beginning, the pitch and
-- the end, below it loudness, vibrato and formants. And: which note is under the mouse? A part of
-- reapertino_panel_pitch.lua. A box is an entry of picture.boxes, see reapertino_pitch_panel_picture.lua.
local abs = math.abs

-- kind: a field of the note, see reapertino_pitch_notes.lua, or "fine": the pitch itself
-- part: 0 = at its left edge, 1 = at its right edge
local HANDLES = {
  { kind = "t0", part = 0, is_above = true, tip = "Bend the beginning" },
  { kind = "fine", part = 0.5, is_above = true, tip = "Fine pitch" },
  { kind = "t1", part = 1, is_above = true, tip = "Bend the end" },
  { kind = "gain", part = 0, is_above = false, tip = "Loudness" },
  { kind = "vib", part = 0.5, is_above = false, tip = "Vibrato" },
  { kind = "form", part = 1, is_above = false, tip = "Formants: bigger or smaller voice" },
}

-- pixels at 100%
local SHORT_NOTE = 34 -- a shorter note only has the handles in its middle
local GAP = 6 -- between the note and its handles
local REACH = 6 -- the mouse may be so far beside a handle
local BESIDE_NOTE, AROUND_NOTE = 1, 12 -- and so far above or below a note, see note_at

return function(panel)
  local px, picture = panel.ui.px, panel.Picture
  local handles = {}

  -- The handles that are drawn now, or nil: a list of {kind, x, y, tip} with
  --   box     of the note they belong to
  --   serial  panel.serial when they were drawn
  handles.shown = nil

  -- the handles of a note with their places
  function handles.of(box)
    local list = {}
    local is_short, gap = box.w < px(SHORT_NOTE), px(GAP)
    for _, handle in ipairs(HANDLES) do
      if not is_short or handle.part == 0.5 then
        list[#list + 1] = {
          kind = handle.kind,
          x = box.x + px(3) + (box.w - px(6)) * handle.part,
          y = handle.is_above and box.y - gap or box.y + box.h + gap,
          tip = handle.tip,
        }
      end
    end
    return list
  end

  -- the handle at this place, or nil
  function handles.at(x, y)
    local shown, found = handles.shown, nil
    if shown and shown.serial == panel.serial then
      for _, handle in ipairs(shown) do
        if abs(x - handle.x) <= px(REACH) and abs(y - handle.y) <= px(REACH) then
          found = handle
        end
      end
    end
    return found
  end

  -- how far x is outside of the box, 0: it is inside
  local function beside(box, x)
    if x < box.x then
      return box.x - x
    elseif x > box.x + box.w then
      return x - box.x - box.w
    end
    return 0
  end

  -- the nearest note at this place. around: also a little further off, where its handles are
  function handles.note_at(x, y, around)
    local best, best_distance
    local above = px(around and AROUND_NOTE or BESIDE_NOTE)
    for _, box in ipairs(picture.boxes) do
      local is_near = x >= box.x - px(3)
        and x < box.x + box.w + px(3)
        and y >= box.y - above
        and y < box.y + box.h + above
      if is_near then
        local distance = abs(y - box.y - box.h / 2) + beside(box, x) * 2
        if not best or distance < best_distance then
          best, best_distance = box, distance
        end
      end
    end
    return best
  end

  return handles
end
