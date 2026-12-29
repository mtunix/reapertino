-- Things that are drawn in several places of the Flex panel: buttons, pop-up fields, sliders, and
-- the colours and words for how far a hit is off. A part of reapertino_panel_flex.lua.
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- ms: a hit gets a warm colour when it is further off than this, or than "Leave alone". It is red
-- after so many more
local QUIET_UNTIL, RED_AFTER = 6, 30

return function(panel)
  local U, C, px = panel.ui, panel.ui.c, panel.ui.px
  local round = panel.round
  local widgets = {}

  -- a grid fits up to this, see F.fit
  widgets.GRID_FITS = 0.6

  local WHITE, BLACK = { 255, 255, 255 }, { 0, 0, 0 }
  local KNOB, DIM_KNOB = { 214, 214, 214 }, { 140, 140, 140 }
  widgets.WHITE, widgets.BLACK = WHITE, BLACK
  widgets.DARK = { 24, 24, 26 } -- behind a text that lies over the picture

  -- ---------------- Colours ----------------
  -- part: 0 = the first colour, 1 = the second one
  function widgets.mix(a, b, part)
    return {
      a[1] + (b[1] - a[1]) * part,
      a[2] + (b[2] - a[2]) * part,
      a[3] + (b[3] - a[3]) * part,
    }
  end
  local mix = widgets.mix

  widgets.CALM = mix(C.sq_green, WHITE, 0.12) -- close enough, in the small pictures

  -- does the grid fit to the hits? Or else near to a line is not good and far from it not bad
  function widgets.grid_fits()
    local fit = panel.fit
    return not fit or (fit.fit or 0) <= widgets.GRID_FITS and not fit.better
  end

  -- is this hit beside a louder one that has the line? It goes along with it, so it is no mistake
  function widgets.is_companion(point)
    return point.second and point.how ~= "hand"
  end

  -- a hit so far off gets no warm colour yet
  function widgets.quiet_limit()
    return max(QUIET_UNTIL, panel.doc.set.leave)
  end

  -- the colour for a hit that is so many ms off: quiet while it is close enough, then amber, then red
  function widgets.colour_of_offset(ms)
    if not widgets.grid_fits() then
      return C.fx_good
    end
    local heat = (abs(ms) - widgets.quiet_limit()) / RED_AFTER
    if heat <= 0 then
      return C.fx_good
    elseif heat < 0.5 then
      return mix(C.fx_good, C.fx_off, min(1, 0.35 + heat * 1.3))
    end
    return mix(C.fx_off, C.fx_bad, min(1, (heat - 0.5) * 2))
  end

  -- ---------------- Words ----------------
  -- "1/8T" -> "1/8 Triplet"
  function widgets.grid_name(grid)
    local size, kind = grid:match("^(1/%d+)(.?)$")
    local words = { T = " Triplet", D = " Dotted" }
    return (size or grid) .. (words[kind] or " Note")
  end

  function widgets.sound_name(sound)
    return sound:sub(1, 1):upper() .. sound:sub(2)
  end

  function widgets.in_ms(v)
    return ("%d ms"):format(round(v))
  end

  function widgets.in_percent(v)
    return v .. " %"
  end

  -- a list of names for a tip, one under the other
  function widgets.name_list(names)
    local MOST = 8
    local text = table.concat(names, "\n", 1, min(MOST, #names))
    if #names > MOST then
      text = text .. "\nand " .. #names - MOST .. " more"
    end
    return text
  end

  -- What is always late or early, in short and as a sentence: "2 and 4 are 13 ms late", "Beats 2 and
  -- 4 are nearly always 13 ms late"
  function widgets.feel_in_words()
    local feel, doc = panel.feel, panel.doc
    if not feel then
      return nil
    end
    local size, kind = doc.set.grid:match("^1/(%d+)(.?)$")
    local steps_in_beat = size / 4 * (kind == "T" and 1.5 or kind == "D" and 2 / 3 or 1)
    local _, beats_in_bar = reaper.TimeMap_GetTimeSigAtTime(0, doc.pos)
    -- the numbers of the beats, nil when there is something else than whole beats
    local beats, is_late, is_early, is_uneven = {}, false, false, false
    for _, step in ipairs(feel.steps) do
      local beat = (step.step - 1) / steps_in_beat + 1
      if beats and beats_in_bar == 4 and abs(beat - round(beat)) < 1e-6 then
        beats[#beats + 1] = round(beat)
      else
        beats = nil
      end
      is_uneven = is_uneven or abs(step.ms - feel.ms) > 3
      if step.ms > 0 then
        is_late = true
      else
        is_early = true
      end
    end
    local side = is_late and is_early and "off" or is_late and "late" or "early"
    if beats and (#beats > 3 or side == "off") then
      beats = nil
    end

    local how_much = (is_uneven and "up to " or "") .. round(abs(feel.ms)) .. " ms " .. side
    if not beats then
      return "Some hits are " .. how_much, "Some hits are nearly always " .. how_much
    end
    local names = table.concat(beats, #beats == 2 and " and " or ", ")
    if #beats == 1 then
      return "Beat " .. names .. " is " .. how_much,
        "Beat " .. names .. " is nearly always " .. how_much
    end
    return names .. " are " .. how_much, "Beats " .. names .. " are nearly always " .. how_much
  end

  -- ---------------- Buttons ----------------
  -- One box with one or more buttons. Each is a table:
  --   id, w      its name for the mouse, its width
  --   pic, text  one of them
  --   tip        the help text
  --   fn         what a click does
  --   press      fn(x, y) at the moment it goes down, for menus: the place below the button
  --   menu       true: with an arrow
  --   on         a colour: it is switched on
  --   off        true: it is grey and does nothing
  --   still      true: only a text
  --   ink        the colour of the text
  -- Gives the right edge
  function widgets.buttons(x, y, h, buttons, back)
    local width = 0
    for _, button in ipairs(buttons) do
      width = width + button.w
    end
    U.box(x, y, width, h, px(4), back or C.sq_btn)
    local left = x
    for i, button in ipairs(buttons) do
      local answer = button.off and {} or U.hit(button.id, left, y, button.w, h, button.tip)
      -- only the outer corners of the box are round
      local side
      if #buttons > 1 then
        side = i == 1 and "left" or i == #buttons and "right" or "none"
      end
      local function fill(colour, alpha)
        if side == "none" then
          U.rect(left, y, button.w, h, colour, alpha)
        else
          U.box(left, y, button.w, h, px(4), colour, alpha, side)
        end
      end

      if button.on and not button.off then
        fill(button.on)
      end
      if button.still then
        answer = {}
      elseif answer.held and answer.over then
        fill(BLACK, 0.25)
      elseif answer.over then
        fill(WHITE, 0.07)
      end
      if i > 1 and not button.on and not buttons[i - 1].on then
        U.rect(left, y + px(5), 1, h - px(10), C.sq_btn_line)
      end

      local inner = button.menu and button.w - px(14) or button.w
      if button.pic then
        U.icon(button.pic, left, y, inner, h, button.off and 0.3 or 0.92)
      else
        local ink = (button.off or button.still) and C.sq_dim or button.ink or C.sq_text
        local alpha = button.off and 0.6 or 1
        U.text(button.text, left + px(4), y, inner - px(7), h, 11, ink, "c", alpha)
      end
      if button.menu then
        U.icon("b_chev", left + button.w - px(16), y, px(12), h, 0.75)
      end

      if answer.press or answer.click then
        U.dirty = true
      end
      if answer.press and button.press then
        button.press(left, y + h)
      elseif answer.click and button.fn then
        button.fn()
      end
      left = left + button.w
    end
    return x + width
  end

  -- A pop-up field: a text with two small arrows. open(x, y) shows its menu. look: {off = grey and
  -- dead, dim = only a grey text, back = colour}
  function widgets.pop_up(id, x, y, w, h, text, open, tip, look)
    look = look or {}
    local answer = look.off and {} or U.hit(id, x, y, w, h, tip)
    U.box(x, y, w, h, px(4), look.back or C.sq_btn)
    if answer.over then
      U.box(x, y, w, h, px(4), WHITE, 0.07)
    end
    local ink = (look.off or look.dim) and C.sq_dim or C.sq_text
    U.text(text, x + px(8), y, w - px(24), h, 11, ink)
    U.icon("updown", x + w - px(15), y, px(11), h, look.off and 0.3 or 0.7)
    if answer.press then
      panel.Changes.flush()
      open(x, y + h)
    end
  end

  -- a slider, only drawn. part: 0 to 1
  function widgets.slider(x, y, w, h, part, is_dim)
    local middle, thick = y + h // 2, max(2, px(3))
    part = max(0, min(1, part))
    local place, knob = floor(w * part + 0.5), px(10)
    U.box(x, middle - thick // 2, w, thick, thick // 2, C.sq_btn2)
    U.box(x, middle - thick // 2, place, thick, thick // 2, is_dim and C.sq_btn_line or C.sq_blue)
    U.box(
      x + place - knob // 2,
      middle - knob // 2,
      knob,
      knob,
      knob // 2,
      is_dim and DIM_KNOB or KNOB
    )
  end

  return widgets
end
