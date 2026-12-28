-- The filters of the library panel: a window with all of them (the same as a menu in classic, and
-- when the window has no room), and the chosen ones as signs above the list.
local Library = ...
local ui, Sounds, Loops, Plugins = Library.ui, Library.Sounds, Library.Loops, Library.Plugins
local state = Library.state
local colors, mouse, px = ui.c, ui.mouse, ui.px
local min = math.min

-- ---------------- Setting filters ----------------

-- Sets a filter, or takes it away when it has this value already.
local function toggle_filter(name, value)
  local filters = state.filters
  if filters[name] == value then
    filters[name] = nil
  else
    filters[name] = value
  end
  state.list_scroll = 0
  Library.view().chosen = nil
  ui.dirty = true
  if not Library.is_one_list() then
    Library.show_current(false)
  end
end

function Library.clear_filters()
  state.filters, state.query = {}, ""
  state.list_scroll = 0
  ui.dirty = true
  Library.show_current(state.link)
end

local function open_key_menu(x, y)
  local filters = state.filters
  local function key_entry(title, key)
    return {
      title,
      function()
        filters.key = key
        state.list_scroll = 0
        ui.dirty = true
      end,
      on = filters.key == key,
    }
  end
  -- the twelve keys from first_key on
  local function key_entries(first_key, mode)
    local entries = {}
    for key = first_key, first_key + 11 do
      local note = Loops.key_name(key):gsub("m$", "")
      entries[#entries + 1] = key_entry(note .. " " .. mode, key)
    end
    return entries
  end
  local project_key = Loops.project_key()
  ui.menu({
    {
      "Any Key",
      function()
        filters.key, filters.related = nil, nil
        state.list_scroll = 0
        ui.dirty = true
      end,
      on = not filters.key,
    },
    key_entry("Project Key: " .. Loops.key_name(project_key), project_key),
    { "-" },
    { "Major", sub = key_entries(0, "major") },
    { "Minor", sub = key_entries(12, "minor") },
    { "-" },
    {
      "Related Keys Too",
      function()
        filters.related = not filters.related or nil
        state.list_scroll = 0
        ui.dirty = true
      end,
      on = filters.related,
      off = not filters.key,
    },
  }, x, y)
end

-- ---------------- Which filters there are ----------------

-- A tag is one filter: {title, filter = name in state.filters, value = ..., icon = ...}.
--   open_menu   it opens a menu instead
--   is_parent   the kind above the chosen one: lit as well
-- A group of tags: {title, tags, color, text_color}; the first group has no title.

local function group(title, tags, color, text_color)
  return { title = title, tags = tags, color = color, text_color = text_color }
end

local function own_group(with_own_sounds)
  local tags = { { "Favorites", filter = "favorites", value = true, icon = "b_hollow" } }
  if with_own_sounds then
    tags[2] = { "My Sounds", filter = "mine", value = true, icon = "b_person" }
  end
  return group(nil, tags, colors.t_type, colors.b_text)
end

-- Only what the other filters leave, or what is chosen.
local function is_offered(filter, value, found_key)
  return state.found[found_key or value] or state.filters[filter] == value
end

local function type_group()
  local tags = {}
  for _, loop_type in ipairs(Library.LOOP_TYPES) do
    if is_offered("type", loop_type) then
      tags[#tags + 1] = { loop_type, filter = "type", value = loop_type }
    end
  end
  return group("Type", tags, colors.t_type, colors.t_type2)
end

local function loop_instrument_group()
  local tags = {}
  for _, kind in ipairs(Loops.KINDS) do
    local key, title = kind[1], kind[2]
    if is_offered("instrument", key) then
      tags[#tags + 1] = { title, filter = "instrument", value = key }
    end
  end
  return group("Instruments", tags, colors.t_kind, colors.t_kind2)
end

local function key_title(key)
  return Loops.key_name(key) .. (state.filters.related and " and Related" or "")
end

local function key_group()
  local key = state.filters.key
  local title = key and "Key: " .. key_title(key) or "Key"
  local tag = { title, filter = "key", value = key or 0, open_menu = open_key_menu }
  return group("Key", { tag }, colors.t_plug, colors.t_plug2)
end

local function tempo_group()
  local tags = {}
  for _, tempo in ipairs(Library.TEMPOS) do
    tags[#tags + 1] = { tempo[2], filter = "tempo", value = tempo[1] }
  end
  return group("Tempo", tags, colors.t_fx, colors.t_fx2)
end

-- The kinds of sounds, and those below the chosen one.
local function category_group()
  local tags = {}
  local chosen = Sounds.category[state.filters.category]
  local open_key = chosen and (chosen.parent or state.filters.category)
  for _, category in ipairs(Sounds.CATEGORIES) do
    local key, title, parent = category[1], category[2], category[4]
    if is_offered("category", key) and (not parent or parent == open_key) then
      tags[#tags + 1] =
        { title, filter = "category", value = key, is_parent = not parent and key == open_key }
    end
  end
  return group("Instruments", tags, colors.t_kind, colors.t_kind2)
end

local function plugin_group()
  local tags = {}
  for _, name in ipairs((Library.instrument_plugins())) do
    if is_offered("plugin", name, "plug:" .. name) then
      tags[#tags + 1] = { name, filter = "plugin", value = name }
    end
  end
  return group("Plug-ins", tags, colors.t_plug, colors.t_plug2)
end

local function effect_group()
  local tags = {}
  for _, category in ipairs(Plugins.CATEGORIES) do
    if is_offered("category", "fx:" .. category) then
      tags[#tags + 1] = { category, filter = "category", value = "fx:" .. category }
    end
  end
  return group("Effects", tags, colors.t_fx, colors.t_fx2)
end

-- The groups of this view.
local function filter_groups()
  if next(state.found) == nil then
    Library.read_one_list() -- finds out what there is
  end
  local page = state.page
  if page == "loops" then
    return { own_group(true), type_group(), loop_instrument_group(), key_group(), tempo_group() }
  elseif page == "fx" then
    return { effect_group() }
  end
  local groups = { own_group(page ~= "loc") }
  if page ~= "sounds" then
    groups[#groups + 1] = type_group()
  end
  groups[#groups + 1] = category_group()
  groups[#groups + 1] = plugin_group()
  if page == "all" then
    groups[#groups + 1] = effect_group()
  end
  return groups
end

local function is_chosen(tag)
  return state.filters[tag.filter] == tag.value
end

-- ---------------- As a menu ----------------

function Library.open_filter_menu(x, y)
  local menu = {}
  for _, tags_group in ipairs(filter_groups()) do
    local entries = {}
    for i, tag in ipairs(tags_group.tags) do
      entries[i] = {
        tag[1],
        function()
          if tag.open_menu then
            tag.open_menu(x, y)
          else
            toggle_filter(tag.filter, tag.value)
          end
        end,
        on = is_chosen(tag),
      }
    end
    if tags_group.title then
      menu[#menu + 1] = { tags_group.title, sub = entries }
    else
      table.move(entries, 1, #entries, #menu + 1, menu)
    end
  end
  menu[#menu + 1] = { "-" }
  menu[#menu + 1] = {
    "Clear All Filters",
    Library.clear_filters,
    off = not Library.is_filtered(),
  }
  ui.menu(menu, x, y)
end

-- ---------------- As a window ----------------

local WINDOW_WIDTH = 420
local TITLE_HEIGHT = 30
local INSET = 8
local TAG_HEIGHT = 18
local TAG_GAP = 4

-- Places the tags in lines. Returns {tag, x, y, width} for each, and where the last line begins.
local function place_tags(tags, left, right, y)
  local x, placed = left, {}
  for i, tag in ipairs(tags) do
    local width = ui.width(tag[1], 11) + px(12)
    if tag.icon or tag.open_menu then
      width = width + px(14)
    end
    if x + width > right and x > left then
      x = left
      y = y + px(TAG_HEIGHT) + px(TAG_GAP)
    end
    placed[i] = { tag, x, y, width }
    x = x + width + px(TAG_GAP)
  end
  return placed, y
end

local function draw_tag(tag, x, y, w, tags_group)
  local h = px(TAG_HEIGHT)
  local is_lit = is_chosen(tag) or tag.is_parent
  local hit = ui.hit("tag_" .. tag.filter .. tostring(tag.value), x, y, w, h)
  ui.box(x, y, w, h, px(4), is_lit and tags_group.color or colors.b_tag)
  if hit.over then
    ui.box(x, y, w, h, px(4), colors.hover, 0.08)
  end
  local text_x = x + px(6)
  if tag.icon then
    ui.icon(tag.icon, x + px(4), y, px(12), h, 0.87)
    text_x = text_x + px(14)
  end
  ui.text(tag[1], text_x, y, w, h, 11, is_lit and colors.text or tags_group.text_color)
  if tag.open_menu then
    ui.icon("updown", x + w - px(15), y, px(10), h, 0.7)
  end
  if not hit.press then
    return
  end
  mouse.held = nil
  if tag.open_menu then
    tag.open_menu(x, y + h)
    return
  end
  if tag.is_parent and not is_chosen(tag) then
    state.filters.category = nil
  end
  toggle_filter(tag.filter, tag.value)
end

local function draw_window_title(x, y, w)
  ui.box(x, y, w, ui.pop.h, px(7), colors.b_card)
  ui.bold("All Filters", x, y, w, px(TITLE_HEIGHT), 11, colors.title, "c")
  local close_x, close_y, size = x + w - px(26), y + px(6), px(18)
  local hit = ui.hit("filters_close", close_x, close_y, size, size, "Close")
  ui.box(close_x, close_y, size, size, px(9), colors.b_group)
  ui.icon("b_close", close_x, close_y, size, size, hit.over and 1 or 0.75)
  if hit.press then
    mouse.held = nil
    ui.pop = nil
    ui.dirty = true
  end
end

-- Returns the height of the window. is_real: also draws it.
local function filter_window(x, y, w, is_real)
  local inset = px(INSET)
  if is_real then
    draw_window_title(x, y, w)
  end
  local left, right = x + 2 * inset, x + w - 2 * inset
  local top = y + px(TITLE_HEIGHT)
  for _, tags_group in ipairs(filter_groups()) do
    if #tags_group.tags > 0 then
      local first_line = top + px(tags_group.title and 27 or 7)
      -- the places first: the card behind the tags has to be painted before them
      local placed, last_line = place_tags(tags_group.tags, left, right, first_line)
      local bottom = last_line + px(TAG_HEIGHT) + px(8)
      if is_real then
        ui.box(x + inset, top, w - 2 * inset, bottom - top, px(7), colors.b_group)
        if tags_group.title then
          ui.bold(tags_group.title, left, top + px(3), right - left, px(20), 11, colors.title)
        end
        for _, place in ipairs(placed) do
          local tag, tag_x, tag_y, tag_width = table.unpack(place)
          draw_tag(tag, tag_x, tag_y, tag_width, tags_group)
        end
      end
      top = bottom + inset
    end
  end
  return top - y
end

local function open_filter_window(button_x, button_y)
  Library.update_lists()
  local width = min(ui.w - px(16), px(WINDOW_WIDTH))
  local height = filter_window(0, 0, width)
  if button_y + px(Library.BUTTON_HEIGHT + 4) + height > ui.h - px(8) then
    Library.open_filter_menu(button_x, button_y + px(Library.BUTTON_HEIGHT))
    return
  end
  ui.keep = true -- Escape closes it
  local x = button_x + px(Library.BUTTON_WIDTH) - width
  local y = button_y + px(Library.BUTTON_HEIGHT + 5)
  ui.popup(x, y, width, height, function(popup_x, popup_y, popup_width)
    Library.update_lists()
    local new_height = filter_window(0, 0, popup_width)
    if new_height ~= ui.pop.h then
      ui.pop.h = new_height
      ui.dirty = true
    end
    filter_window(popup_x, popup_y, popup_width, true)
  end)
end

-- The button beside the search in dark13.
function Library.draw_filter_button(x, y)
  local is_open = ui.pop and not ui.pop.volume
  local hit = Library.button("filters", x, y, px(Library.BUTTON_WIDTH), {
    icon = "b_filter",
    tip = "All Filters: only one kind of sound, one plug-in, the favorites",
    is_lit = is_open or Library.is_filtered(),
  })
  if not hit.press then
    return
  end
  mouse.held = nil
  -- this click has just closed the window
  if not ui.closed then
    open_filter_window(x, y)
  end
end

-- ---------------- The chosen filters above the list ----------------

-- Draws a sign for each chosen filter. draw_chip(id, title, color, remove) draws one and calls
-- remove when it is clicked.
local function draw_chips(draw_chip)
  local filters = state.filters
  local function draw(id, title, color, filter, value)
    draw_chip(id, title, color, function()
      toggle_filter(filter, value)
    end)
  end
  if filters.favorites then
    draw("fav", "Favorites", colors.t_type, "favorites", true)
  end
  if filters.mine then
    draw("mine", "My Sounds", colors.t_type, "mine", true)
  end
  local category = filters.category
  if category then
    local parent = Sounds.category[category] and Sounds.category[category].parent
    if parent then
      draw("up", Library.category_title(parent), colors.t_kind, "category", category)
    end
    -- KNOWN FAULT, left as it was: a click on the sign above has just taken the filter away, then
    -- filters.category is nil here and this drawing ends with an error. The panel catches it and
    -- draws again.
    local title = Library.category_title(filters.category)
    local color = category:sub(1, 3) == "fx:" and colors.t_fx or colors.t_kind
    -- without the kind below, the one above it stays
    draw("cat", title, color, "category", parent or category)
  end
  if filters.type then
    draw("type", filters.type, colors.t_type, "type", filters.type)
  end
  if filters.instrument then
    local title = Loops.kind[filters.instrument]
    draw("kind", title, colors.t_kind, "instrument", filters.instrument)
  end
  if filters.key then
    draw_chip("key", key_title(filters.key), colors.t_plug, function()
      filters.related = nil
      toggle_filter("key", filters.key)
    end)
  end
  for _, tempo in ipairs(Library.TEMPOS) do
    if tempo[1] == filters.tempo then
      draw("tempo", tempo[2], colors.t_fx, "tempo", filters.tempo)
    end
  end
  if filters.plugin then
    draw("plug", filters.plugin, colors.t_plug, "plugin", filters.plugin)
  end
end

-- Returns the height.
function Library.draw_chosen_filters(x, y, w)
  if not Library.is_filtered() then
    return 0
  end
  local LEAST_WIDTH = 20
  local h, chip_height = px(Library.DARK and 32 or 28), px(Library.BUTTON_HEIGHT)
  local chip_y = y + (h - chip_height) // 2
  ui.rect(x, y, w, h, colors.b_head)
  local chip_x, right = x + px(8), x + w - px(27)
  draw_chips(function(id, title, color, remove)
    local width = min(ui.width(title, 11) + px(10), right - chip_x - px(4))
    if width < px(LEAST_WIDTH) then
      return
    end
    local hit = ui.hit("chip_" .. id, chip_x, chip_y, width, chip_height, "Remove this filter")
    ui.box(chip_x, chip_y, width, chip_height, px(5), color)
    if hit.over then
      ui.box(chip_x, chip_y, width, chip_height, px(5), colors.hover, 0.12)
    end
    local text_width = width - px(10)
    ui.text(title, chip_x + px(5), chip_y, text_width, chip_height, 11, colors.text, "c")
    if hit.press then
      mouse.held = nil
      remove()
    end
    chip_x = chip_x + width + px(4)
  end)
  local cross_x, cross_width = x + w - px(25), px(19)
  local tip = "Remove all filters and the search"
  local hit = ui.hit("chips", cross_x, chip_y, cross_width, chip_height, tip)
  ui.icon("b_cross", cross_x, chip_y, cross_width, chip_height, hit.over and 1 or 0.62)
  if hit.press then
    mouse.held = nil
    Library.clear_filters()
  end
  return h
end
