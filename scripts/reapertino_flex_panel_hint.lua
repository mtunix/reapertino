-- The line at the bottom of the settings of the Flex panel, mostly empty: what would fit better. Only
-- the most important thing, and only what the engine tells. A part of reapertino_panel_flex.lua.
local abs = math.abs

return function(panel)
  local U, C, px = panel.ui, panel.ui.c, panel.ui.px
  local listen, changes, commands = panel.Listen, panel.Changes, panel.Commands
  local widgets, round, plural = panel.Widgets, panel.round, panel.plural
  local run = commands.run
  local hint = {}

  -- Each kind of hint gives {text, tip, fn, is_warning}. Without fn it is only a sentence

  -- "1/8 Triplet", but "1/8" and not "1/8 Note"
  local function short_grid(grid)
    return (widgets.grid_name(grid):gsub(" Note$", ""))
  end

  local function no_grid(quantizes)
    local tip =
      "Quantize would move them, but not into time. Move single hits by hand, or leave them as they are"
    if quantizes then
      tip = "Quantize moves them, but not into time. Switch it off, or move single hits by hand"
    end
    return { text = "These hits follow no grid", tip = tip, is_warning = true }
  end

  local function several_players(groups)
    local name_of, lines = {}, {}
    for i, member in ipairs(panel.doc.members) do
      name_of[member.it] = panel.lanes[i].name
    end
    for i, group in ipairs(groups) do
      local names = {}
      for k, item in ipairs(group) do
        names[k] = name_of[item]
      end
      lines[i] = table.concat(names, ", ")
    end
    return {
      text = "Several players: flex separately",
      tip = widgets.name_list(lines)
        .. "\nClick, and each one gets their own timing. Microphones of one kit must stay together: Functions > Flex Together",
      fn = function()
        run.separate(groups)
      end,
    }
  end

  local function better_grid(better)
    local swing = better.swing ~= 50 and ", swing " .. better.swing .. " %" or ""
    local tip = "Click to use this grid"
    if not panel.doc.set.quantize then
      tip = tip .. ". Quantize stays off"
    end
    return {
      text = "Fits " .. short_grid(better.grid) .. swing .. " better",
      tip = tip,
      fn = run.use_better_grid,
      is_warning = true,
    }
  end

  -- shift: ms that all hits are late (more than 0) or early
  local function move_region(shift)
    local ms, is_late = round(abs(shift)) .. " ms ", shift > 0
    local side = is_late and "late" or "early"
    local _, count = commands.touching_sets()
    local regions = plural(count, "region", "regions")
    local tip = ("All hits are %s by about the same. Click to move the %s %s%s: nothing is stretched"):format(
      side,
      regions,
      ms,
      is_late and "to the left" or "to the right"
    )
    local others = count - #panel.entries[panel.shown].set
    if others == 1 then
      tip = tip .. ". The selected region that touches it goes along"
    elseif others > 1 then
      tip = tip .. ". The " .. others .. " selected regions that touch it go along"
    end
    return { text = "All " .. ms .. side .. ": move " .. regions, tip = tip, fn = run.move_to_grid }
  end

  local function too_loose()
    return {
      text = "Too loose for " .. short_grid(panel.doc.set.grid),
      tip = "The hits lie so far from the lines that Quantize may take the wrong line for some of them. Try a coarser grid, or move those by hand",
    }
  end

  -- w: so much room there is
  local function keep_feel(quantizes, w)
    local text, sentence = widgets.feel_in_words()
    -- in a narrow window the settings are narrower too
    if U.width(text .. ": keep it", 11) > w - px(8) then
      text = text:gsub("up to ", "")
    end
    local tip = sentence
      .. ". Click to keep that: Quantize then brings each hit to its usual place, not to the line"
    if not quantizes then
      tip = tip .. ". It stays off"
    end
    return {
      text = text .. ": keep it",
      tip = tip,
      fn = function()
        changes.set("feel", true, "Flex feel")
      end,
      is_warning = true,
    }
  end

  local function long_stretches()
    return {
      text = "Long stretches: use Default",
      tip = "With "
        .. widgets.sound_name(panel.doc.set.sound)
        .. " an attack after a very long stretch can be heard twice. Click to change the sound to Default",
      fn = run.use_default_sound,
    }
  end

  local function most_important(quantizes, w)
    local fit, set = panel.fit, panel.doc.set
    if not fit.better and not fit.loose and (fit.fit or 0) > widgets.GRID_FITS then
      return no_grid(quantizes)
    end
    local groups = listen.doubtful_groups()
    if groups then
      return several_players(groups)
    elseif fit.better then
      return better_grid(fit.better)
    elseif fit.shift then
      return move_region(fit.shift)
    elseif fit.loose then
      return too_loose()
    elseif panel.feel and not set.feel then
      return keep_feel(quantizes, w)
    elseif next(panel.twice) then
      return long_stretches()
    end
  end

  function hint.draw(x, y, w, h)
    if not panel.plan or not panel.fit then
      return
    end
    local set = panel.doc.set
    local quantizes = set.on and set.quantize
    local one = most_important(quantizes, w)
    if not one then
      return
    end
    -- a warning is only one while Quantize is on
    local ink = one.is_warning and quantizes and C.fx_off or nil
    if one.fn then
      widgets.buttons(x, y, h, {
        {
          id = "hint",
          text = one.text,
          w = w,
          fn = one.fn,
          tip = one.tip,
          ink = ink,
          off = panel.must_wait(),
        },
      })
    else
      U.text(one.text, x, y, w, h, 11, ink or C.sq_dim, "c")
      U.hit("hint", x, y, w, h, one.tip)
    end
  end

  return hint
end
