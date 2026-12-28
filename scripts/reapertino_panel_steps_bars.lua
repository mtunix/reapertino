-- The window of the step sequencer: the two bars at the top, the banner below them, and what is
-- shown where there is no pattern.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. The first bar belongs to
-- the window, the second one to the pattern: its left part stands above the headers of the rows and
-- has the same buttons for all rows, its right part has the name of the region, pages and length.
local panel = ...
local r = reaper
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, settings, changes = panel.state, panel.settings, panel.changes
local colours, layout, widgets = panel.colours, panel.layout, panel.widgets
local commands, menus, patterns = panel.commands, panel.menus, panel.patterns
local recording, sound, bars = panel.recording, panel.sound, panel.bars
local C, px, mouse = ui.c, ui.px, ui.mouse
local BLACK, mix, when = colours.BLACK, colours.mix, colours.when
local floor, max, min = math.floor, math.max, math.min

local BUTTON_Y, BUTTON_H = 7, 22 -- of the first bar
local GAP = 8 -- between groups of buttons
local EDGE = 9 -- space at both ends of the bars

-- narrow windows leave buttons out: they are shown from this width of the window on, at 100 %
local MIDI_FROM, MONO_FROM, LIVE_FROM = 680, 760, 620
local LONG_MODES_FROM, FIT_FROM, ROW_HEIGHT_FROM = 900, 860, 960

-- how many small lines a page shows at most
local MOST_PAGE_ROWS = 10

-- ---------------- The first bar ----------------

-- a button that switches a setting on and off
local function setting_button(name, id, icon, width, tip, colour)
  return {
    id = id,
    icon = icon,
    width = px(width),
    colour = when(settings[name], colour),
    tip = tip,
    click = function()
      settings.toggle(name)
    end,
  }
end

-- the left side: menus, browser, inspector, MIDI, mono. -> where the next group begins
local function first_bar_left(window_width)
  local y, h, x = px(BUTTON_Y), px(BUTTON_H), px(EDGE)
  local pattern = state.pattern
  local function add(buttons)
    x = widgets.buttons(x, y, h, buttons) + px(GAP)
  end
  local function menu(id, text, width, show)
    return { id = id, text = text, arrow = "b_chev", width = px(width), press = show }
  end
  add({
    menu("m_edit", "Edit", 54, menus.show_edit),
    menu("m_fn", "Functions", 86, menus.show_functions),
    menu("m_view", "View", 56, menus.show_view),
  })
  add({
    setting_button("browser", "browser", "sq_browser", 27, "Pattern browser", C.sq_blue),
    setting_button("inspector", "insp", "sq_settings", 27, "Inspector", C.sq_blue),
  })
  if window_width >= MIDI_FROM then
    add({
      {
        id = "midiin",
        icon = "sq_midiin",
        width = px(29),
        colour = when(state.step_input and pattern, C.sq_red),
        disabled = not pattern,
        tip = "Step input: played notes go into the selected step",
        click = recording.toggle_step_input,
      },
      setting_button("sound", "midiout", "sq_midiout", 29, "Play notes while editing", C.sq_green),
    })
  end
  if window_width >= MONO_FROM then
    add({
      {
        id = "mono",
        icon = "sq_mono",
        width = px(28),
        colour = when(pattern and pattern.mono, C.sq_blue),
        disabled = not pattern,
        tip = "Mono: one step at a time in a column",
        click = commands.toggle_mono,
      },
    })
  end
  return x
end

-- "On/Off", another edit mode, and the menu of all. -> right edge
local function mode_selector(x, window_width)
  local room = ui.w - x - px(22 + 9 + (window_width >= LIVE_FROM and 80 or 40))
  local width = min(px(window_width >= LONG_MODES_FROM and 115 or 84), room // 2)
  if width < px(44) then
    return x
  end
  local mode = settings.mode
  local title = edit.MODE[mode].title
  if mode == "vel" and width >= px(110) then
    title = "Velocity / Value"
  end
  return widgets.buttons(x, px(BUTTON_Y), px(BUTTON_H), {
    {
      id = "e_on",
      text = "On/Off",
      width = width,
      colour = when(state.on_mode, C.sq_blue),
      tip = "Click steps on and off",
      click = function()
        state.set_mode("on")
      end,
    },
    {
      id = "e_other",
      text = title,
      width = width,
      colour = when(not state.on_mode, C.sq_blue),
      tip = "Edit mode of all rows",
      click = function()
        state.set_mode(mode)
      end,
    },
    {
      id = "e_pick",
      icon = "updown",
      width = px(22),
      tip = "Edit mode",
      press = menus.show_modes,
    },
  })
end

-- the slider for the height of the rows, its right end at `right`. -> its left edge
local function row_height_slider(right)
  local y, h, w = px(BUTTON_Y), px(BUTTON_H), px(44)
  local x = right - w
  local lowest, span = settings.LOWEST_ROW, settings.HIGHEST_ROW - settings.LOWEST_ROW
  local answer = ui.hit("tall", x - px(4), y, w + px(8), h, "Height of the rows")
  if answer.held then
    if settings.fit then
      settings.set("fit", false)
    end
    settings.set_row_height(lowest + (mouse.x - x) * span / w)
  end
  local height = (layout.row_height or px(settings.tall)) / ui.k
  local knob = max(0, min(w, floor((height - lowest) * w / span + 0.5)))
  local middle = y + h // 2
  ui.box(x, middle - px(1.5), w, px(3), px(1.5), C.sq_btn2)
  ui.box(x, middle - px(1.5), knob, px(3), px(1.5), C.sq_blue)
  ui.box(x + knob - px(5), middle - px(5), px(10), px(10), px(5), { 214, 214, 214 })
  ui.icon("sq_tall", x - px(18), y, px(9), h, 0.8)
  return x - px(26)
end

local function width_button(wide, id, icon, width, tip)
  return {
    id = id,
    icon = icon,
    width = px(width),
    colour = when(settings.wide == wide, colours.CHOSEN_BUTTON),
    tip = tip,
    click = function()
      commands.set_wide(wide)
    end,
  }
end

local function toggle_fit()
  if settings.fit then
    -- the rows stay as high as they are now
    settings.set_row_height((layout.row_height or px(settings.NORMAL_ROW)) / ui.k)
  end
  settings.toggle("fit")
end

local function toggle_live()
  recording.toggle_live()
  if state.recording and not state.is_playing() then
    ui.say("Start playback and play: the notes go into the pattern.", false, 6)
  end
end

-- the right side, from the right end on: as many groups as have room
local function first_bar_right(left_end, window_width)
  local y, h = px(BUTTON_Y), px(BUTTON_H)
  local right = ui.w - px(EDGE)
  local function add(width, from_width, buttons)
    if right - width < left_end + px(GAP) or window_width < from_width then
      return false
    end
    right = right - width
    widgets.buttons(right, y, h, buttons)
    return true
  end

  local has_widths = add(px(52), ROW_HEIGHT_FROM, {
    width_button(false, "narrow", "sq_narrow", 24, "All steps"),
    width_button(true, "wide", "sq_wide", 28, "Wide steps"),
  })
  if has_widths then
    ui.icon("sq_broad", right - px(20), y, px(16), h, 0.8)
    right = row_height_slider(right - px(28))
  end
  local has_fit = add(px(28), FIT_FROM, {
    {
      id = "fit",
      icon = "sq_fit",
      width = px(28),
      colour = when(settings.fit, C.sq_blue),
      tip = "Fit the rows to the window",
      click = toggle_fit,
    },
  })
  if has_fit then
    right = right - px(GAP)
  end
  local has_preview = add(px(28), 0, {
    {
      id = "preview",
      icon = "i_speaker",
      width = px(28),
      colour = when(sound.is_preview_on(), C.sq_blue),
      disabled = not state.pattern,
      tip = "Play only this pattern",
      click = sound.toggle_preview,
    },
  })
  if has_preview then
    right = right - px(GAP)
  end
  add(px(32), LIVE_FROM, {
    {
      id = "live",
      icon = "sq_live",
      width = px(32),
      colour = when(state.recording, C.sq_red),
      disabled = not state.pattern,
      tip = "Live record: notes you play while the project runs go into the pattern",
      click = toggle_live,
    },
  })
end

function bars.draw_first()
  ui.rect(0, 0, ui.w, px(layout.BAR), C.sq_bar)
  local window_width = ui.w / ui.k -- at 100 %
  local x = first_bar_left(window_width)
  first_bar_right(mode_selector(x, window_width), window_width)
end

-- ---------------- The second bar: all rows ----------------

local function add_button(x, y, h)
  local button = {
    id = "add",
    icon = "b_plus",
    arrow = "b_chev",
    width = px(38),
    tip = "Add a row",
    press = menus.show_add,
  }
  if state.learn then
    button = {
      id = "add",
      text = "Learn",
      width = px(40),
      colour = state.learn == "add" and C.sq_red or C.sq_amber,
      tip = "Learn is on. Click to end it",
      click = function()
        recording.toggle_learn(state.learn)
      end,
    }
  end
  widgets.button(x, y, h, button)
end

-- x, dice, down and up as in the headers, for all rows
local function value_buttons(right, y, h)
  local mode = state.mode()
  local title = edit.MODE[mode].title
  local function randomize()
    commands.randomize(mode, true)
  end
  widgets.button(right - px(18), y, h, {
    id = "p_x",
    icon = "sq_clear",
    width = px(18),
    tip = "Clear " .. title .. " of all rows",
    click = function()
      commands.clear(mode, true)
    end,
  }, C.sq_btn2)
  widgets.button(right - px(41), y, h, {
    id = "p_dice",
    icon = "sq_dice",
    width = px(18),
    tip = "Randomize all rows. Right-click: settings",
    click = randomize,
    right_click = function(x, menu_y)
      if mode ~= "loop" then
        widgets.dice_popup(mode, x, menu_y, randomize)
      end
    end,
  }, C.sq_btn2)
  local function all_rows(pattern)
    return pattern.rows
  end
  widgets.down_up("p_n", right - px(82), y, px(36), h, mode, all_rows, title .. " of all rows")
end

local function pattern_fields(pattern, right, y, h)
  local function rotate_button(id, icon, by, tip)
    return {
      id = id,
      icon = icon,
      width = px(18),
      tip = tip,
      click = function()
        commands.rotate(by, nil, true)
      end,
    }
  end
  widgets.buttons(right - px(123), y, h, {
    rotate_button("p_l", "sq_left", -1, "Rotate the pattern to the left"),
    rotate_button("p_r", "sq_right", 1, "Rotate the pattern to the right"),
  })
  widgets.popup_field({
    id = "p_mode",
    x = right - px(165),
    y = y,
    w = px(38),
    h = h,
    icon = "sq_" .. pattern.mode,
    tip = "Playback mode: " .. engine.MODE_NAME[pattern.mode],
    open = function(x, menu_y)
      ui.menu(menus.playback_modes(pattern.mode, commands.set_mode), x, menu_y)
    end,
  })
  widgets.popup_field({
    id = "p_rate",
    x = right - px(219),
    y = y,
    w = px(50),
    h = h,
    text = engine.RATE_NAME[pattern.rate],
    tip = "Step rate",
    open = function(x, menu_y)
      ui.menu(menus.rates(pattern.rate, commands.set_rate), x, menu_y)
    end,
  })
end

-- ---------------- The second bar: region, pages, length ----------------

function bars.length_text(pattern)
  return pattern.len .. (pattern.len == 1 and " Step" or " Steps")
end

local function region_name()
  local name = ""
  if state.exists(state.take, "MediaItem_Take*") then
    name = r.GetTakeName(state.take)
  end
  if name == "" and state.track_exists() then
    name = select(2, r.GetTrackName(state.track))
  end
  return name ~= "" and name or "Pattern"
end

local function rename_region(text, old_name)
  local name = edit.clean_name(text)
  if changes.is_region_free() and name and name ~= old_name then
    changes.undo_step("Rename region", function()
      r.GetSetMediaItemTakeInfo_String(state.take, "P_NAME", name, true)
    end)
  end
end

-- between x and right. -> its width
local function name_field(x, right, y, h)
  local name = region_name()
  local w = min(px(170), max(px(70), ui.width(name, 12) + px(20)), right - x)
  if w <= px(40) then
    return w
  end
  ui.box(x, y, w, h, px(4), C.sq_field)
  local answer = ui.hit("name", x, y, w, h, "Double-click to rename the region")
  if not ui.typing("name", x + px(8), y, w - px(16), h, 12, C.sq_text) then
    ui.text(name, x + px(8), y, w - px(14), h, 12, ui.track_ink(layout.track_colour))
  end
  if answer.double then
    changes.type_in("name", name, function(text)
      rename_region(text, name)
    end)
  end
  return w
end

-- a page as a small picture of its steps
local function draw_page(pattern, page, x, y, w, h)
  local is_shown = page == state.page
  local ground = C.sq_btn2
  if is_shown then
    ground = { 150, 150, 150 }
  end
  ui.rect(x, y, w, h, ground)
  ui.rect(x + 1, y + 1, w - 2, h - 2, BLACK, is_shown and 1 or 0.8)
  local shown = layout.steps_shown
  local inner_w, inner_h = w - px(6), h - px(4)
  local dot_w = max(1, floor(inner_w / shown) - 1)
  local count = min(#pattern.rows, MOST_PAGE_ROWS)
  local dot_h = max(1, floor(inner_h / count) - 1)
  for k = 0, count - 1 do
    local row = pattern.rows[floor(k * #pattern.rows / count) + 1]
    local colour = colours.shades(row).on
    for i = 1, min(shown, pattern.len - page * shown) do
      local step = row.steps[page * shown + i]
      if step and step.on then
        local dot_x = x + px(3) + floor((i - 1) * inner_w / shown)
        local dot_y = y + px(2) + floor(k * inner_h / count)
        ui.rect(dot_x, dot_y, dot_w, dot_h, colour, is_shown and 1 or 0.55)
      end
    end
  end
end

-- in the middle between x and right
local function pages(pattern, x, right, y, h)
  local gap, count = px(10), layout.pages
  local room = right - x
  local w = min(px(88), (room + gap) // count - gap)
  if count <= 1 or w < px(14) then
    return
  end
  x = x + max(0, (room - count * (w + gap) + gap) // 2)
  for page = 0, count - 1 do
    local first = page * layout.steps_shown + 1
    local last = min(pattern.len, (page + 1) * layout.steps_shown)
    local tip = "Steps " .. first .. " to " .. last
    local answer = ui.hit("page" .. page, x, y, w, h, tip)
    draw_page(pattern, page, x, y, w, h)
    if answer.press then
      state.page = page
      ui.dirty = true
    end
    if answer.right then
      state.page = page
      menus.show_page(first, last)
    end
    x = x + w + gap
  end
end

local function draw_region_part(pattern, y, h)
  local x, right = layout.left + layout.header_width + px(GAP), ui.w - px(EDGE)
  local length_w = px(96)
  widgets.popup_field({
    id = "p_len",
    x = right - length_w,
    y = y,
    w = length_w,
    h = h,
    text = bars.length_text(pattern),
    tip = "Pattern length",
    open = function(menu_x, menu_y)
      ui.menu(menus.lengths(), menu_x, menu_y)
    end,
  })
  right = right - length_w - px(10)
  local name_w = name_field(x, right, y, h)
  pages(pattern, x + name_w + px(10), right - px(10), y, h)
end

function bars.draw_second()
  local left, top = layout.left, px(layout.BAR)
  ui.rect(left, top, ui.w - left, px(layout.BAR), C.sq_bar)
  ui.rect(left, top + px(layout.BAR), ui.w - left, 1, C.sq_line)
  if not state.pattern then
    return
  end
  local pattern = state.shown_pattern()
  local y, h = top + px(7), px(21)
  local right = left + layout.header_width - px(10) -- as the buttons in the headers
  add_button(left + px(8), y, h)
  if layout.header_width >= px(200) then
    value_buttons(right, y, h)
  end
  if layout.header_width >= px(280) then
    pattern_fields(pattern, right, y, h)
  end
  draw_region_part(pattern, y, h)
end

-- ---------------- The banner ----------------

-- what engine.check() says about the notes in the region: {text, button = writes the pattern again,
-- take_over = the button that makes the pattern from the notes}
local BANNERS = {
  changed = {
    text = "The notes were changed outside of the Step Sequencer.",
    button = "Use the Pattern Again",
    take_over = "Take Over the Changes",
  },
  stretch = {
    text = "The region was stretched, its notes are off the grid.",
    button = "Write the Pattern Again",
  },
  short = { text = "The region is longer than its notes.", button = "Fill the Region" },
  new = { text = "This pattern has no notes in the region yet.", button = "Write the Pattern" },
}

function bars.draw_banner()
  local banner = BANNERS[state.check]
  if not banner then
    return
  end
  local x, y, w, h = layout.left, px(layout.BARS), ui.w - layout.left, px(layout.BANNER)
  ui.rect(x, y, w, h, mix(C.sq_amber, BLACK, 0.55))
  ui.rect(x, y + h - 1, w, 1, BLACK, 0.5)
  local right = x + w - px(9)
  local function button(id, text, click)
    local button_w = ui.width(text, 11) + px(20)
    if right - button_w < x + px(60) then
      return
    end
    right = right - button_w
    widgets.button(
      right,
      y + px(6),
      px(21),
      { id = id, text = text, width = button_w, click = click },
      mix(C.sq_amber, BLACK, 0.2)
    )
    right = right - px(8)
  end
  button("again", banner.button, patterns.write_again)
  if banner.take_over then
    button("over", banner.take_over, patterns.take_over_changes)
  end
  ui.icon("i_info", x + px(8), y, px(16), h, 0.9)
  ui.text(banner.text, x + px(30), y, right - x - px(38), h, 11, C.sq_text)
end

-- ---------------- No pattern ----------------

-- why there is none. -> text, title of a button that helps, what it does
local function why_empty()
  if state.kind == "plain" then
    return "This is a normal MIDI region.", "Convert to Pattern…", patterns.convert_to_pattern
  elseif state.kind == "newer" then
    return "A newer version of this program made this pattern. Its notes play as they are, "
      .. "but it cannot be changed here."
  elseif state.kind == "audio" then
    return "This is an audio region. Select a pattern region, or a place without a region."
  elseif state.track then
    local name = state.track_name(state.track)
    return "No region at the playhead on " .. name .. ".", "Create Pattern", patterns.create_region
  end
  return "Select a pattern region, or an instrument track."
end

function bars.draw_empty()
  local x, y, w = layout.left, px(layout.BARS), ui.w - layout.left
  ui.rect(x, y, w, ui.h - y, C.sq_grid)
  local middle = y + (ui.h - y) // 2
  local text, title, action = why_empty()
  local text_y = middle - px(title and 28 or 10)
  ui.text(text, x + px(12), text_y, w - px(24), px(20), 12, C.sq_dim, "c")
  if title then
    local button_w = px(150)
    widgets.button(x + (w - button_w) // 2, middle + px(2), px(24), {
      id = "make",
      text = title,
      width = button_w,
      colour = C.sq_blue,
      click = action,
    })
  end
end
