-- The window of the step sequencer: the browser. A list of the user's own patterns, of those that
-- come with this program, and of templates, with a search.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`.
--
-- An entry of the list is a group {title} or a pattern {name, id, and factory = its entry in
-- reapertino_pattern_factory.lua, or kind and text as they are saved}
local panel = ...
local ui, engine, factory = panel.ui, panel.engine, panel.factory
local state, colours, layout = panel.state, panel.colours, panel.layout
local widgets, patterns, browser = panel.widgets, panel.patterns, panel.browser
local C, px, mouse = ui.c, ui.px, ui.mouse
local floor, max, min = math.floor, math.max, math.min

local LINE = 20 -- height of an entry
local FOOT = 29 -- height of the place for the button at the bottom

local search = ""
local scroll = 0 -- entries above the first one that is shown
local closed = {} -- [title of a group] = true
local used_id = nil -- the pattern that was used last

-- ---------------- What is in the list ----------------

-- the user's own ones. -> patterns, templates
local function users_patterns()
  local own_patterns, own_templates = {}, {}
  for _, saved in ipairs(patterns.saved()) do
    local entry = {
      name = saved.name,
      kind = saved.kind,
      text = saved.text,
      id = saved.kind .. "|" .. saved.name,
    }
    table.insert(saved.kind == "pattern" and own_patterns or own_templates, entry)
  end
  return own_patterns, own_templates
end

-- all groups that have something for the search, and the patterns of those that are open
local function find_entries()
  local list = {}
  local wanted = search:lower()
  local function add_group(title, entries)
    local found = {}
    for _, entry in ipairs(entries) do
      if entry.name:lower():find(wanted, 1, true) then
        found[#found + 1] = entry
      end
    end
    if #found == 0 then
      return
    end
    list[#list + 1] = { title = title }
    if not closed[title] or wanted ~= "" then
      table.move(found, 1, #found, #list + 1, list)
    end
  end

  local own_patterns, own_templates = users_patterns()
  add_group("My Patterns", own_patterns)
  for _, group in ipairs(factory.groups) do
    local entries = {}
    for _, pattern in ipairs(group.patterns) do
      entries[#entries + 1] = { name = pattern.name, factory = pattern, id = "f|" .. pattern.name }
    end
    if group.title == factory.TEMPLATES then
      table.move(own_templates, 1, #own_templates, #entries + 1, entries)
    end
    add_group(group.title, entries)
  end
  return list
end

local function build(entry)
  if entry.factory then
    return factory.build(engine, entry.factory)
  end
  return engine.decode(entry.text)
end

-- ---------------- Drawing and mouse ----------------

local function clear_search()
  search = ""
end

local function search_field(y, w)
  local x, field_w, h = px(9), w - px(18), px(21)
  ui.box(x, y, field_w, h, px(5), C.sq_field)
  ui.icon("b_lens", px(14), y, px(12), h, 0.6)
  local is_typing = ui.edit and ui.edit.id == "find"
  if ui.hit("find", x, y, field_w, h).press and not is_typing then
    ui.type("find", search, function(text)
      search = text
    end, function(text)
      search = text
      scroll = 0
    end)
    ui.edit.stop = clear_search
  end
  local text_x, text_w = px(30), w - px(48)
  if not ui.typing("find", text_x, y, text_w, h, 11, C.sq_text) then
    if search ~= "" then
      ui.text(search, text_x, y, text_w, h, 11, C.sq_text)
    else
      ui.text("Search patterns", text_x, y, text_w, h, 11, C.sq_dim)
    end
  end
  if search ~= "" and ui.hit("nofind", w - px(27), y, px(17), h, "Clear").click then
    clear_search()
  end
  if search ~= "" then
    ui.icon("b_close", w - px(27), y, px(17), h, 0.7)
  end
end

local function show_menu(entry)
  local list = {
    {
      "Use This Pattern",
      function()
        patterns.use(build(entry), entry.name)
      end,
    },
    {
      "New Region with This Pattern",
      function()
        patterns.create_region(build(entry), entry.name)
      end,
    },
  }
  if entry.kind then
    list[3] = { "-" }
    list[4] = {
      "Delete…",
      function()
        patterns.delete_saved(entry.kind, entry.name)
      end,
    }
  end
  ui.menu(list)
end

local function group_line(entry, y, w, h, answer)
  local title = entry.title
  ui.icon(closed[title] and "b_more" or "b_chev", px(7), y, px(12), h, 0.7)
  ui.text(title, px(24), y, w - px(40), h, 11, C.sq_dim)
  if answer.click then
    closed[title] = not closed[title] or nil
  end
end

local function pattern_line(entry, y, w, h, answer)
  if used_id == entry.id then
    ui.box(px(6), y, w - px(17), h, px(4), C.sq_blue)
  elseif answer.over then
    ui.box(px(6), y, w - px(17), h, px(4), colours.WHITE, 0.06)
  end
  ui.text(entry.name, px(24), y, w - px(40), h, 11, C.sq_text)
  if answer.click then
    used_id = entry.id
    patterns.use(build(entry), entry.name)
  end
  if answer.right then
    used_id = entry.id
    show_menu(entry)
  end
end

local function draw_list(top, bottom, w)
  local line_h = px(LINE)
  local list = find_entries()
  local count = max(1, (bottom - top) // line_h) -- that have room
  if ui.inside(0, top, w, bottom - top) and mouse.wheel ~= 0 then
    scroll = scroll - 3 * (mouse.wheel > 0 and 1 or -1)
    mouse.wheel = 0
    ui.dirty = true
  end
  scroll = max(0, min(#list - count, scroll))
  for i = 1, min(count, #list - scroll) do
    local entry = list[scroll + i]
    local y = top + (i - 1) * line_h
    local answer = ui.hit("b" .. (entry.id or entry.title), 0, y, w - px(9), line_h)
    local draw_entry = entry.title and group_line or pattern_line
    draw_entry(entry, y, w, line_h, answer)
  end
  if #list == 0 then
    ui.text("Nothing found", 0, top + px(8), w, line_h, 11, C.sq_dim, "c")
  end
  if #list > count then
    local bar_h = bottom - top - px(4)
    local thumb = max(px(20), bar_h * count // #list)
    local thumb_y = top + floor((bar_h - thumb) * scroll / (#list - count))
    ui.box(w - px(8), thumb_y, px(5), thumb, px(2.5), C.b_thumb)
  end
end

function browser.draw()
  local top, w = px(layout.BAR), layout.browser_width
  local h = ui.h - top
  ui.rect(0, top, w, h, C.sq_side)
  ui.rect(w - 1, top, 1, h, C.sq_side_edge)
  search_field(top + px(8), w)
  local foot_y = ui.h - px(FOOT)
  draw_list(top + px(8) + px(29), foot_y, w)
  ui.rect(0, foot_y, w - 1, px(FOOT), C.sq_side)
  ui.rect(0, foot_y, w - 1, 1, C.sq_side_edge)
  widgets.button(px(9), foot_y + px(5), px(20), {
    id = "b_save",
    text = "Save Pattern…",
    width = w - px(18),
    disabled = not state.pattern,
    click = function()
      patterns.save("pattern")
    end,
  }, C.sq_side_box)
end
