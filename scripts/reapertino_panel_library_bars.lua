-- Everything around the lists of the library panel: at the top the title or the large track icon,
-- the search and the choice of the view; below the lists the path, the track and the last bar.
local Library = ...
local r = reaper
local ui, Sounds, Loops, Plugins = Library.ui, Library.Sounds, Library.Loops, Library.Plugins
local state = Library.state
local DARK = Library.DARK
local colors, mouse, px = ui.c, ui.mouse, ui.px
local floor, max, min = math.floor, math.max, math.min
local is_track, track_name = Library.is_track, Library.track_name

local BUTTON_WIDTH, BUTTON_HEIGHT = Library.BUTTON_WIDTH, Library.BUTTON_HEIGHT
-- from one button to the next
local BUTTON_STEP = BUTTON_WIDTH + 6

-- for a track without a colour
local NO_COLOR = { 128, 134, 140 }

local function draw_line(x, y, w)
  ui.rect(x, y, w, 1, colors.b_line)
end

-- ---------------- Buttons ----------------

-- Draws a button and returns the mouse on it, see ui.hit. options: icon or text, tip, is_lit, and
-- is_off when it cannot be used.
local function button(id, x, y, w, options)
  local h, is_off = px(BUTTON_HEIGHT), options.is_off
  local hit = ui.hit(id, x, y, w, h, options.tip)
  local color = colors.b_button
  if is_off then
    color = colors.b_dead
  elseif options.is_lit then
    color = colors.on
  end
  ui.box(x, y, w, h, px(5), color)
  if not is_off and hit.over then
    ui.box(x, y, w, h, px(5), colors.hover, hit.held and 0.16 or 0.07)
  end
  if options.icon then
    ui.icon(options.icon, x, y, w, h, is_off and 0.4 or 0.87)
  elseif options.text then
    local text_color = is_off and colors.b_small or colors.b_text
    ui.text(options.text, x + px(4), y, w - px(8), h, 11, text_color, "c")
  end
  if is_off then
    return { over = hit.over }
  end
  return hit
end
Library.button = button

-- classic: the button with the menu "More"
function Library.draw_options_button(y)
  local x, h = px(8), px(BUTTON_HEIGHT)
  local hit = button("more", x, y, px(33), { tip = "Options" })
  ui.icon("b_options", px(14), y, px(12), h, 0.87)
  ui.icon("b_chev", px(29), y, px(8), h, 0.6)
  if hit.press then
    mouse.held = nil
    Library.open_more_menu(x, y + h)
  end
end

-- ---------------- Title in dark13 ----------------

-- The name of the panel, Link to Selection, Replace Mode. Returns the height.
local function draw_title()
  local h, y = px(32), px(6)
  local x = ui.w - px(8 + BUTTON_WIDTH)
  ui.rect(0, 0, ui.w, h, colors.b_head)
  draw_line(0, h - 1, ui.w)
  local replace_hit = button("replace", x, y, px(BUTTON_WIDTH), {
    icon = "b_replace",
    tip = "Replace Mode: a click on a sound loads it onto the selected track. "
      .. "Off: a click only chooses it, a double click makes a new track",
    is_lit = state.replace,
  })
  if replace_hit.press then
    state.replace = Library.save_switch("replace", not state.replace)
  end
  x = x - px(BUTTON_STEP)
  local link_hit = button("link", x, y, px(BUTTON_WIDTH), {
    icon = "b_link",
    tip = "Link to Selection: the browser follows the selected track",
    is_lit = state.link,
  })
  if link_hit.press then
    state.link = Library.save_switch("link", not state.link)
    if state.link then
      Library.follow_track()
      Library.show_current(true)
    end
  end
  -- in the middle, but not under the buttons
  local text_width = ui.width("Browser", 11)
  local text_x = max(px(8), min((ui.w - text_width) // 2, x - text_width - px(8)))
  ui.bold("Browser", text_x, 0, x - text_x, h - 1, 11, colors.title)
  return h
end

-- ---------------- The track ----------------

-- The drawing in the colour of the track; only the sound wave stands on a tile when it is small,
-- as in the track list.
local function draw_track_icon(x, y, is_large, back_color)
  local track = state.track
  local HAS_COLOR = 0x1000000
  local native_color = floor(r.GetMediaTrackInfo_Value(track, "I_CUSTOMCOLOR"))
  local color
  if native_color & HAS_COLOR ~= 0 then
    color = { r.ColorFromNative(native_color & 0xFFFFFF) }
  end
  local symbol = Library.is_master(track) and "wave" or Library.track_symbol(track)
  local ink = ui.track_ink(color or NO_COLOR)
  if is_large then
    ui.tinted("h_" .. symbol, x, y, ink, back_color)
  elseif symbol == "wave" then
    local w, h = ui.size("s_wave")
    ui.box(x, y, w, h, px(4), color or ink)
    ui.image("s_wave", x, y)
  else
    ui.tinted("g_" .. symbol, x, y, ink, back_color)
  end
end

-- What the track plays, or why it plays nothing.
local function sound_text()
  local track, current = state.track, state.current
  local loading = Library.loading()
  if loading then
    return "Loading " .. loading.name .. " …"
  elseif current.name or current.setting then
    return current.name or current.setting
  elseif Library.is_master(track) then
    return "Audio effects only"
  end
  local slot = Sounds.place(track)
  if slot < 0 then
    return "No instrument"
  end
  return Plugins.slot_name(track, slot)
end

-- A click on the track opens or closes the window of its instrument. Returns true when the mouse
-- is on it.
local function handle_track_mouse(x, y, w, h)
  local slot = Library.instrument_slot()
  if not slot then
    return false
  end
  local tip = "Click: open the window of " .. Plugins.slot_name(state.track, slot)
  local hit = ui.hit("header", x, y, w, h, tip)
  if hit.click then
    Library.toggle_instrument_window(slot)
  end
  return hit.over
end

local function revert_tip(sound)
  if sound then
    return "Load " .. sound.name .. " again, without your changes"
  end
  return "Load the sound again, without your changes"
end

local SAVE_TIP = "Save all plug-ins of this track as a channel strip setting"

-- dark13: where Logic shows what is being played: the track, its sound, Revert, Save.
function Library.draw_track(x0, y)
  local h, w = px(46), ui.w - x0
  ui.rect(x0, y, w, h, colors.b_foot)
  local icon_width, icon_height = ui.size("g_piano")
  local x = x0 + px(8)
  if not is_track(state.track) then
    ui.text("No Track Selected", x, y, w - px(16), h, 11, colors.b_path)
    return
  end
  local button_x = ui.w - px(8 + BUTTON_WIDTH)
  local button_y = y + (h - px(BUTTON_HEIGHT)) // 2
  local is_over = handle_track_mouse(x0, y, button_x - px(BUTTON_WIDTH + 12) - x0, h)
  draw_track_icon(x, y + (h - icon_height) // 2, false, colors.b_foot)
  local save_hit = button("save", button_x, button_y, px(BUTTON_WIDTH), {
    icon = "b_save",
    tip = SAVE_TIP,
    is_off = not Library.can_save(),
  })
  if save_hit.click then
    Library.save_setting()
  end
  button_x = button_x - px(BUTTON_STEP)
  local sound = Library.sound_to_revert()
  local revert_hit = button("revert", button_x, button_y, px(BUTTON_WIDTH), {
    icon = "b_revert",
    tip = revert_tip(sound),
    is_off = not sound,
  })
  if revert_hit.click then
    Library.revert()
  end
  local text_x = x + icon_width + px(8)
  local room = button_x - px(8) - text_x
  ui.bold(track_name(state.track), text_x, y + px(6), room, px(17), 11, colors.title)
  local color = is_over and colors.b_text or colors.b_path
  ui.text(sound_text(), text_x, y + px(23), room, px(16), 10, color)
end

-- ---------------- Head in classic ----------------

local function view_title()
  if state.page == "loc" then
    return Library.folder_name(state.folder)
  elseif state.page == "fx" then
    return "Audio Effects"
  elseif state.page == "all" then
    return "Everything"
  elseif state.page == "loops" then
    return "Loops"
  end
  return state.filters.plugin or "All Sounds"
end

-- The title in the head is a menu with the views; it also has a view for each plug-in.
local function draw_view_menu()
  local head_width = ui.width("Library", 12)
  local gap, arrow_width = px(10), px(13)
  local title = view_title()
  local title_width = min(ui.width(title, 12), ui.w - head_width - gap - px(40))
  local x = (ui.w - head_width - gap - title_width - arrow_width) // 2
  local y, h = px(5), px(20)
  ui.bold("Library", x, y, head_width + px(2), h, 12, colors.b_path)
  x = x + head_width + gap
  local tip = "Which sounds are shown"
  local hit = ui.hit("view", x - px(4), y, title_width + px(24), h, tip)
  ui.text(title, x, y, title_width, h, 12, hit.over and colors.text or colors.title)
  ui.icon("updown", x + title_width + px(4), y, px(10), h, 0.85)
  if hit.press then
    mouse.held = nil
    Library.open_view_menu(x - px(4), y + h)
  end
end

-- "Library", what is shown, the large track icon and the sound. Loops need no track. Returns the
-- height.
local function draw_head()
  local track, w = state.track, ui.w
  local is_loops, is_low = state.page == "loops", ui.h < px(520)
  local h = px(146)
  if is_loops then
    h = px(29)
  elseif is_low then
    h = px(58)
  end
  ui.rect(0, 0, w, h, colors.b_head)
  draw_view_menu()
  -- the menu may have changed the view: this frame is drawn as it began
  if is_loops then
    draw_line(0, h - 1, w)
    return h
  end
  if not is_track(track) then
    local text_y = px(is_low and 30 or 60)
    ui.text("No Track Selected", 0, text_y, w, px(20), 12, colors.b_path, "c")
    return h
  end
  handle_track_mouse(0, px(28), w, h - px(28))
  local text_width = w - px(16)
  if is_low then
    local text = track_name(track) .. ": " .. sound_text()
    ui.text(text, px(8), px(28), text_width, px(20), 12, colors.b_path, "c")
    return h
  end
  local icon_width = ui.size("h_piano")
  draw_track_icon((w - icon_width) // 2, px(33), true, colors.b_head)
  local text_y = px(103)
  ui.text(track_name(track), px(8), text_y, text_width, px(18), 12, colors.title, "c")
  ui.text(sound_text(), px(8), text_y + px(18), text_width, px(17), 11, colors.b_path, "c")
  return h
end

-- Returns the height.
function Library.draw_top()
  if DARK then
    return draw_title()
  end
  return draw_head()
end

-- ---------------- Search ----------------

local SEARCH_ID = "search"

local function search_hint()
  if DARK then
    return "Search"
  elseif state.page == "loops" then
    return "Search Loops"
  end
  return "Search Sounds"
end

-- The cross at the right end of the field.
local function draw_clear_button(right, y, h)
  local x, w = right - px(20), px(20)
  local hit = ui.hit("clear", x, y, w, h, "Clear the search")
  ui.icon("b_cross", right - px(18), y, px(14), h, hit.over and 1 or 0.62)
  if hit.press then
    mouse.held = nil
    ui.finish(true)
    Library.search("")
    Library.show_current(true)
  end
end

-- classic: the lens opens the filters.
local function handle_lens(x, y, h)
  local tip = "Filters: only one kind of sound, one plug-in, the favorites"
  if ui.hit("lens", x, y, px(29), h, tip).press then
    mouse.held = nil
    if ui.edit then
      ui.finish(true)
    end
    Library.open_filter_menu(x, y + h)
  end
end

-- Returns the height.
function Library.draw_search(y)
  local h = px(DARK and 33 or 30)
  ui.rect(0, y, ui.w, h, colors.b_head)
  draw_line(0, y + h - 1, ui.w)
  local x, w = px(8), ui.w - 2 * px(8)
  local field_y, field_height = y + px(3), px(22)
  if DARK then
    field_y, field_height = y + px(6), px(20)
    w = w - px(BUTTON_STEP)
  end
  local border, border_alpha, edge = colors.b_edge, 1, 1
  if ui.edit and ui.edit.id == SEARCH_ID then
    border, border_alpha, edge = colors.accent, 0.7, px(DARK and 1 or 2)
  end
  ui.box(x, field_y, w, field_height, px(5), border, border_alpha)
  ui.box(
    x + edge,
    field_y + edge,
    w - 2 * edge,
    field_height - 2 * edge,
    px(5) - edge,
    colors.b_field
  )
  ui.icon("b_lens", x + px(7), field_y, px(11), field_height, 0.6)
  if not DARK then
    ui.icon("b_chev", x + px(19), field_y, px(8), field_height, 0.45)
  end
  local text_x = x + px(DARK and 20 or 31)
  local text_width = w - (text_x - x) - px(20)
  local is_typing = ui.typing(SEARCH_ID, text_x, field_y, text_width, field_height, 11, colors.text)
  if not is_typing then
    local text, color = state.query, colors.b_text
    if text == "" then
      text, color = search_hint(), colors.b_hint
    end
    ui.text(text, text_x, field_y, text_width, field_height, 11, color)
  end
  if state.query ~= "" then
    draw_clear_button(x + w, field_y, field_height)
  end
  if not DARK then
    handle_lens(x, field_y, field_height)
  end
  if not is_typing and ui.hit(SEARCH_ID, x, field_y, w - px(20), field_height).press then
    mouse.held = nil
    Library.type_search()
  end
  if DARK then
    Library.draw_filter_button(ui.w - px(8 + BUTTON_WIDTH), y + px(6))
  end
  return h
end

-- ---------------- Choice of the view in dark13 ----------------

-- {page, icon, title, tip}
local VIEWS = {
  { "all", "b_grid", "All", "All: sounds, loops, settings and effects in one list" },
  {
    "loops",
    "b_wave",
    "Loops & One-Shots",
    "Loops and one-shots: listen to them in the tempo of the project, "
      .. "then drag them into the tracks",
  },
  {
    "sounds",
    "b_keys",
    "Instruments",
    "Instruments: the sounds of your instruments and your settings",
  },
  { "fx", "b_knob", "Effects", "Effects: audio and MIDI effects" },
}

-- The button with the user's folders. name: of the folder that is open, shown if there is room for
-- it, or nil.
local function draw_locations_button(x, y, free, name)
  local h, name_width = px(BUTTON_HEIGHT), 0
  if name then
    name_width = max(0, min(free, ui.width(name, 11) + px(5)))
  end
  if name_width < px(24) then
    name_width = 0
  end
  local hit = button("nav_loc", x, y, px(40) + name_width, {
    tip = "My locations: your own folders with sounds",
    is_lit = name ~= nil,
  })
  ui.icon("b_folder", x + px(8), y, px(12), h, 0.87)
  if name_width > 0 then
    ui.text(name, x + px(26), y, name_width - px(4), h, 11, colors.on_text)
  end
  ui.icon("b_chev", x + name_width + px(25), y, px(8), h, 0.6)
  if hit.press then
    mouse.held = nil
    Library.open_locations_menu(x, y + h)
  end
end

-- Compact navigation: a row of buttons, the chosen one with its name if there is room for it.
-- Returns the height.
function Library.draw_compact_navigation(y)
  local h, button_y, button_height = px(33), y + px(7), px(BUTTON_HEIGHT)
  ui.rect(0, y, ui.w, h, colors.b_head)
  -- a click changes these, which shows with the next picture
  local chosen_page = state.page
  local folder_name = chosen_page == "loc" and Library.folder_name(state.folder) or nil
  local free = ui.w - px(16) - #VIEWS * px(BUTTON_STEP) - px(40)
  local x = px(8)
  for _, view in ipairs(VIEWS) do
    local page, icon, title, tip = table.unpack(view)
    local is_chosen = page == chosen_page
    local title_width = 0
    if is_chosen then
      title_width = ui.width(title, 11) + px(16)
      if page == "loops" and title_width > free then
        title = "Loops"
        title_width = ui.width(title, 11) + px(16)
      end
      if title_width > free then
        title_width = 0
      end
    end
    local has_title = title_width > 0
    local hit = button("nav_" .. page, x, button_y, px(BUTTON_WIDTH) + title_width, {
      icon = not has_title and icon or nil,
      tip = tip,
      is_lit = is_chosen,
    })
    if has_title then
      ui.icon(icon, x + px(8), button_y, ui.size(icon), button_height, 0.95)
      ui.text(title, x + px(27), button_y, title_width, button_height, 11, colors.on_text)
    end
    if hit.press then
      mouse.held = nil
      Library.show_view(page)
    end
    x = x + px(BUTTON_WIDTH) + title_width + px(6)
  end
  draw_locations_button(x, button_y, free, folder_name)
  return h
end

-- The width of the navigation at the left; 0 without it.
function Library.side_width()
  if state.compact or not DARK then
    return 0
  end
  return ui.w >= px(430) and px(160) or px(38)
end

-- The navigation as Logic shows it when nothing was changed: at the left, only its icons when the
-- panel is narrow.
function Library.draw_side_navigation(top, w)
  local entry_height = px(BUTTON_HEIGHT)
  local bottom = ui.h - px(Library.FOOTER_HEIGHT)
  local is_wide = w > px(60)
  ui.rect(0, top, w, ui.h - top, colors.b_head)
  ui.rect(w - 1, top, 1, ui.h - top, colors.b_line)
  local y = top + px(7)

  local function draw_entry(id, icon, title, is_chosen, tip)
    if y + entry_height > bottom then
      return {}
    end
    local x, width = px(6), w - px(12)
    local entry_tip = not is_wide and tip or nil
    local hit = ui.hit("nav_" .. id, x, y - px(1), width, entry_height + px(2), entry_tip)
    if is_chosen then
      ui.box(x, y, width, entry_height, px(5), colors.b_button, 1)
    elseif hit.over then
      ui.box(x, y, width, entry_height, px(5), colors.hover, 0.05)
    end
    if is_wide then
      ui.icon(icon, px(13), y, px(13), entry_height, 0.87)
      ui.text(title, px(33), y, w - px(42), entry_height, 11, colors.b_text)
    else
      ui.icon(icon, x, y, width, entry_height, 0.87)
    end
    if hit.press then
      mouse.held = nil
    end
    y = y + px(21)
    return hit
  end

  -- what is chosen is the same for all entries, also when a click changes the view
  local chosen_page = state.page
  for i, view in ipairs(VIEWS) do
    local page, icon, title, tip = table.unpack(view)
    if draw_entry(page, icon, title, page == chosen_page, tip).press then
      Library.show_view(page)
    end
    if i == 1 then
      y = y + px(8)
    end
  end

  local folders = Sounds.folders()
  if #folders > 0 then
    if y + px(8) < bottom then
      ui.rect(px(6), y + px(7), w - px(12), 1, colors.b_thumb, 0.75)
    end
    y = y + px(15)
    if is_wide then
      ui.bold("Locations", px(14), y, w - px(20), entry_height, 10, colors.b_small)
      y = y + px(20)
    end
  end
  for _, folder in ipairs(folders) do
    local is_chosen = state.page == "loc" and state.folder == folder
    local title = Library.folder_name(folder)
    local hit = draw_entry("loc" .. folder, "b_folder", title, is_chosen, folder)
    if hit.press then
      Library.show_view("loc", folder)
    elseif hit.right then
      Library.open_location_menu(folder)
    end
  end

  local add_hit = button("add", px(6), bottom + px(7), px(BUTTON_WIDTH), {
    icon = "b_plus",
    tip = "Add Location: a folder with your own sounds",
  })
  if add_hit.click then
    Library.add_folder()
  end
end

-- ---------------- Below the lists ----------------

-- The folders down to the chosen sound; a click goes back to one.
function Library.draw_path(x0, y)
  local h, w = px(20), ui.w - x0
  ui.rect(x0, y, w, h, colors.b_list)
  ui.rect(x0, y, w, 1, DARK and colors.b_track or colors.b_line)
  local path = Library.view().path
  local parts = {}
  for i, folder in ipairs(path) do
    parts[i] = { title = Library.category_title(folder), column = i }
  end
  local entry = Library.chosen_entry()
  if entry then
    parts[#parts + 1] = { title = entry.name }
  end

  -- without room the first ones are left out
  local arrow_width = px(15)
  local total_width = -arrow_width
  for _, part in ipairs(parts) do
    total_width = total_width + ui.width(part.title, 11) + arrow_width
  end
  local first = 1
  while total_width > w - px(24) and first < #parts do
    total_width = total_width - ui.width(parts[first].title, 11) - arrow_width
    first = first + 1
  end

  local x = x0 + px(12)
  for i = first, #parts do
    local part = parts[i]
    local width = min(ui.width(part.title, 11), ui.w - px(12) - x)
    local hit = {}
    if part.column then
      hit = ui.hit("path_" .. i, x - px(3), y, width + px(6), h)
    end
    local color = hit.over and colors.text or colors.b_path
    ui.text(part.title, x, y + 1, width, h - 1, 11, color)
    x = x + width
    if hit.press then
      mouse.held = nil
      ui.keep = true
      local new_path = table.move(path, 1, part.column, 1, {})
      Library.open_path(new_path, part.column)
    end
    if i < #parts then
      ui.icon("b_more", x, y + 1, arrow_width, h - 1, 0.5)
      x = x + arrow_width
    end
  end
end

-- "1,234 Items", or while the first search runs "1,234 files".
local function amount_text()
  local files = Sounds.version == 0 and Sounds.scanning()
  if state.page == "loops" and Loops.version == 0 then
    files = Loops.scanning() or files
  end
  if files then
    return Library.count_text(files) .. " files"
  end
  local count
  if Library.is_one_list() then
    count = #state.items
  else
    count = #(state.column_rows[#state.column_rows] or {})
  end
  return Library.count_text(count) .. (count == 1 and " Item" or " Items")
end

-- dark13: the order, how many entries, volume, More
local function draw_dark_footer(x0, y, h)
  local button_x, button_y = ui.w - px(8 + BUTTON_WIDTH), y + px(7)
  local more_hit = button("more", button_x, button_y, px(BUTTON_WIDTH), {
    icon = "b_dots",
    tip = "More",
  })
  if more_hit.press then
    mouse.held = nil
    Library.open_more_menu(button_x, y + px(7 + BUTTON_HEIGHT))
  end
  if Library.is_player_shown() then
    button_x = button_x - px(BUTTON_STEP)
    Library.draw_volume_button(button_x, button_y)
  end
  local x, room = x0 + px(8), button_x - x0 - px(16)
  if not Library.is_one_list() then
    ui.text(amount_text(), x, y + 1, room, h - 1, 9, colors.b_small)
    return
  end
  local column = state.page == "loops" and state.loop_sort or state.sort
  local line_y, line_height = y + px(3), px(15)
  local width = ui.text("Sorted by: ", x, line_y, room, line_height, 10, colors.b_path) + px(3)
  local title = Library.SORT_TITLES[column]
  ui.bold(title, x + width, line_y, room - width, line_height, 10, colors.title)
  ui.text(amount_text(), x, y + px(17), room, px(12), 9, colors.b_small)
end

-- The setting that "Delete" deletes: the chosen one, or without a choice that of the track.
local function setting_to_delete()
  local entry = Library.chosen_entry()
  if entry then
    return entry.file and entry or nil
  end
  if state.current.setting then
    for _, setting in ipairs(Library.settings) do
      if setting.file and setting.name == state.current.setting then
        return setting
      end
    end
  end
end

-- As in Logic 11: options, Revert, Delete, Save
local function draw_classic_footer(y)
  local top, gap = y + px(8), px(7)
  Library.draw_options_button(top)
  local width = min(px(60), (ui.w - px(16 + 33) - 3 * gap) // 3)
  local sound, setting = Library.sound_to_revert(), setting_to_delete()
  local revert_hit = button("revert", px(8 + 33) + gap, top, width, {
    text = "Revert",
    tip = sound and revert_tip(sound),
    is_off = not sound,
  })
  if revert_hit.click then
    Library.revert()
  end
  local delete_hit = button("delete", ui.w - px(8) - 2 * width - gap, top, width, {
    text = "Delete",
    tip = setting and "Delete the setting " .. setting.name,
    is_off = not setting,
  })
  if delete_hit.click then
    Library.delete_setting(setting)
  end
  local save_hit = button("save", ui.w - px(8) - width, top, width, {
    text = "Save…",
    tip = SAVE_TIP,
    is_off = not Library.can_save(),
  })
  if save_hit.click then
    Library.save_setting()
  end
end

function Library.draw_footer(x0)
  local h = px(Library.FOOTER_HEIGHT)
  local y, w = ui.h - h, ui.w - x0
  ui.rect(x0, y, w, h, colors.b_foot)
  draw_line(x0, y, w)
  if DARK then
    draw_dark_footer(x0, y, h)
  elseif state.page == "loops" then
    Library.draw_loops_footer(y)
  else
    draw_classic_footer(y)
  end
end
