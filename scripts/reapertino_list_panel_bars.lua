-- The bars above and below the list: tabs, menus, filter buttons, the row with the button +, and
-- the line at the bottom. A part of reapertino_panel_lists.lua.
--
-- Each function of the module draws one bar at the height y and returns where the next one begins.
return function(panel)
  local r = reaper
  local U, Data, Rows, Edits = panel.ui, panel.data, panel.Rows, panel.Edits
  local Menus = panel.Menus
  local Mouse, COLOR, px = U.mouse, U.c, U.px
  local max, min, abs = math.max, math.min, math.abs
  local Bars = {}

  -- ---------------- Sizes ----------------
  -- All in pixels at 100 percent. The look "dark13" has a higher foot and higher buttons.
  local IS_DARK13 = U.look.variant == "dark13"
  local TEXT_SIZE, SMALL_TEXT_SIZE = 11, 10
  local BAR_HEIGHT = 32
  local BUTTON_WIDTH, BUTTON_HEIGHT = 27, IS_DARK13 and 19 or 18
  local BUTTON_TOP = 6 -- from the upper edge of the bar
  local GAP = 6 -- between buttons
  local EDGE = 8 -- left and right of everything
  local RADIUS = 5 -- of the corners
  local TAB_WIDTH = 75 -- at most
  local POPUP_MARGINS = 27 -- what the text of a button with a menu cannot use
  local FILTER_BAR_HEIGHT, FILTER_HEIGHT, FILTER_ROW = 51, 16, 22
  local FILTERS_PER_ROW, FILTER_GAP = 4, 5
  Bars.FOOT_HEIGHT = IS_DARK13 and 33 or 27

  -- ---------------- Buttons ----------------

  local function draw_bar(y, h, color, line_color)
    U.rect(0, y, U.w, h, color or COLOR.b_head)
    if line_color then
      U.rect(0, y + h - 1, U.w, 1, line_color)
    end
  end

  local function draw_hover(x, y, w, h, alpha)
    U.box(x, y, w, h, px(RADIUS), COLOR.hover, alpha)
  end

  -- The empty button. state: "on" lit, "off" cannot be used, nil normal
  local function draw_button_face(x, y, w, h, mouse, state)
    local color = COLOR.b_button
    if state == "off" then
      color = COLOR.b_dead
    elseif state == "on" then
      color = COLOR.on
    end
    U.box(x, y, w, h, px(RADIUS), color)
    if mouse.over and state ~= "off" then
      draw_hover(x, y, w, h, mouse.held and 0.16 or 0.07)
    end
  end

  -- A button with an icon or a letter: content = {icon = } or {text = }. Returns true when it was
  -- clicked.
  local function button(id, x, y, content, tip, state)
    local w, h = px(BUTTON_WIDTH), px(BUTTON_HEIGHT)
    local mouse = U.hit(id, x, y, w, h, tip)
    draw_button_face(x, y, w, h, mouse, state)
    if content.icon then
      U.icon(content.icon, x, y, w, h, state == "off" and 0.4 or 0.87)
    else
      local color = COLOR.b_text
      if state == "off" then
        color = COLOR.b_small
      elseif state == "on" then
        color = COLOR.on_text
      end
      U.text(content.text, x + px(4), y, w - px(8), h, TEXT_SIZE, color, "c")
    end
    return mouse.click and state ~= "off"
  end

  -- A button that opens a menu below it. entries: a function that makes them
  local function popup_button(id, x, y, w, text, tip, is_off, entries)
    local h = px(BUTTON_HEIGHT)
    local mouse = U.hit(id, x, y, w, h, tip)
    draw_button_face(x, y, w, h, mouse, is_off and "off" or nil)
    local color = is_off and COLOR.b_small or COLOR.b_text
    U.text(text, x + px(9), y, w - px(POPUP_MARGINS), h, TEXT_SIZE, color)
    U.icon("updown", x + w - px(17), y, px(10), h, is_off and 0.3 or 0.8)
    if mouse.press and not is_off then
      Mouse.held = nil
      U.menu(entries(), x, y + h)
    end
  end

  -- Entries of which one is chosen. choices: list of {value, text}
  local function choice_entries(choices, chosen, choose)
    local entries = {}
    for _, choice in ipairs(choices) do
      local value, text = choice[1], choice[2]
      entries[#entries + 1] = {
        text,
        function()
          choose(value)
        end,
        on = value == chosen,
      }
    end
    return entries
  end

  -- ---------------- Tabs ----------------

  -- Where the tabs begin, and as the last one where they end. All are as wide as each other when
  -- the names fit, else each as its name needs it.
  local function tab_edges(x, width)
    local count = #panel.PAGES
    local total, widest = 0, 0
    for _, page in ipairs(panel.PAGES) do
      local text_width = U.width(page.name, TEXT_SIZE)
      total = total + text_width
      widest = max(widest, text_width)
    end
    local edges = { x }
    for i, page in ipairs(panel.PAGES) do
      if widest + px(12) <= width // count then
        edges[i + 1] = x + width * i // count
      elseif i == count then
        edges[i + 1] = x + width
      else
        local text_width = U.width(page.name, TEXT_SIZE)
        edges[i + 1] = edges[i] + text_width + (width - total) // count
      end
    end
    return edges
  end

  function Bars.tabs(y)
    draw_bar(y, px(BAR_HEIGHT), nil, COLOR.b_line)
    local top, h = y + px(BUTTON_TOP), px(BUTTON_HEIGHT)
    local width = min(U.w - px(2 * EDGE), px(#panel.PAGES * TAB_WIDTH))
    local left = (U.w - width) // 2
    U.box(left, top, width, h, px(6), COLOR.le_tab)
    local edges = tab_edges(left, width)
    for i, page in ipairs(panel.PAGES) do
      local x, w = edges[i], edges[i + 1] - edges[i]
      local is_shown = page.id == panel.page
      local mouse = U.hit("tab_" .. page.id, x, top, w, h)
      if is_shown then
        U.box(x, top, w, h, px(6), COLOR.on)
      elseif mouse.over then
        U.box(x, top, w, h, px(6), COLOR.hover, 0.06)
      end
      if i > 1 and not is_shown and panel.PAGES[i - 1].id ~= panel.page then
        U.rect(x, top + px(4), 1, h - px(8), COLOR.le_split)
      end
      local color = is_shown and COLOR.on_text or COLOR.b_text
      U.text(page.name, x + px(2), top, w - px(4), h, TEXT_SIZE, color, "c")
      if mouse.press then
        Mouse.held = nil
        Rows.show_page(page.id)
      end
    end
    return y + px(BAR_HEIGHT)
  end

  -- ---------------- Menus ----------------

  -- The three menus side by side in one box. Returns its right edge.
  local function draw_menus(x, y, room)
    local menus = {
      { name = "Edit", entries = Menus.edit },
      { name = panel.page == "event" and "Functions" or "Options", entries = Menus.functions },
      { name = "View", entries = Menus.view },
    }
    local text_width = 0
    for _, menu in ipairs(menus) do
      text_width = text_width + U.width(menu.name, TEXT_SIZE)
    end
    -- what each menu gets besides its text; the arrows only when there is room for them
    local extra = min(px(25), (room - text_width) // #menus)
    local has_arrows = extra >= px(22)
    if not has_arrows then
      extra = max(px(6), min(px(16), extra))
    end

    local h = px(BUTTON_HEIGHT)
    U.box(x, y, text_width + #menus * extra, h, px(RADIUS), COLOR.b_button)
    for i, menu in ipairs(menus) do
      local w = U.width(menu.name, TEXT_SIZE) + extra
      local mouse = U.hit("menu_" .. i, x, y, w, h)
      if mouse.over then
        draw_hover(x, y, w, h, 0.07)
      end
      if i > 1 then
        U.rect(x, y + px(4), 1, h - px(8), COLOR.le_split)
      end
      if has_arrows then
        U.text(menu.name, x + px(7), y, w, h, TEXT_SIZE, COLOR.b_text)
        U.icon("b_chev", x + w - px(15), y, px(8), h, 0.8)
      else
        U.text(menu.name, x, y, w, h, TEXT_SIZE, COLOR.b_text, "c")
      end
      if mouse.press then
        Mouse.held = nil
        if U.edit then
          U.finish(true)
        end
        U.menu(menu.entries(), x, y + h)
      end
      x = x + w
    end
    return x
  end

  function Bars.menus(y)
    draw_bar(y, px(BAR_HEIGHT), nil, COLOR.le_edge)
    local x, top = px(EDGE), y + px(BUTTON_TOP)
    if panel.page == "event" then
      local tip = "Up to the regions of the project"
      if button("up", x, top, { icon = "le_up" }, tip, not panel.region and "off" or nil) then
        Rows.close_region()
      end
      x = x + px(BUTTON_WIDTH + GAP)
    end
    local right = draw_menus(x, top, U.w - px(EDGE + BUTTON_WIDTH + GAP) - x)
    local tip = "The list follows the playhead"
    local state = panel.follow_playhead and "on" or nil
    if button("follow", right + px(GAP), top, { icon = "le_catch" }, tip, state) then
      panel.follow_playhead = panel.save_switch("follow", not panel.follow_playhead)
    end
    return y + px(BAR_HEIGHT)
  end

  -- ---------------- Filters ----------------

  local function save_hidden_kinds()
    local ids = {}
    for _, kind in ipairs(panel.KINDS) do
      if panel.hidden[kind.id] then
        ids[#ids + 1] = kind.id
      end
    end
    panel.save_setting("hide", table.concat(ids, " "))
  end

  -- Which names fit on all buttons: "name", "short" or "shortest".
  local function fitting_names(room)
    for _, names in ipairs({ "name", "short" }) do
      local fits = true
      for _, kind in ipairs(panel.KINDS) do
        if U.width(kind[names], SMALL_TEXT_SIZE) > room then
          fits = false
        end
      end
      if fits then
        return names
      end
    end
    return "shortest"
  end

  -- One button for each kind of event, lit when it is shown.
  function Bars.filters(y)
    draw_bar(y, px(FILTER_BAR_HEIGHT), COLOR.le_band, COLOR.le_edge)
    local gap = px(FILTER_GAP)
    local total = U.w - px(2 * EDGE) + gap
    local names = fitting_names(total // FILTERS_PER_ROW - gap - px(7))
    for i, kind in ipairs(panel.KINDS) do
      local place, row = (i - 1) % FILTERS_PER_ROW, (i - 1) // FILTERS_PER_ROW
      local x = px(EDGE) + total * place // FILTERS_PER_ROW
      local w = px(EDGE) + total * (place + 1) // FILTERS_PER_ROW - gap - x
      local top, h = y + px(BUTTON_TOP) + row * px(FILTER_ROW), px(FILTER_HEIGHT)
      local is_shown = not panel.hidden[kind.id]
      local tip = kind.id == "text" and "Texts and lyrics" or kind.name
      local mouse = U.hit("filter_" .. kind.id, x, top, w, h, tip)
      U.box(x, top, w, h, px(RADIUS), is_shown and COLOR.on or COLOR.b_button)
      if mouse.over then
        draw_hover(x, top, w, h, 0.08)
      end
      local color = is_shown and COLOR.on_text or COLOR.b_text
      U.text(kind[names], x + px(2), top, w - px(4), h, SMALL_TEXT_SIZE, color, "c")
      if mouse.click then
        panel.hidden[kind.id] = is_shown
        save_hidden_kinds()
        if panel.region then
          Rows.load()
        end
        U.dirty = true
      end
    end
    return y + px(FILTER_BAR_HEIGHT)
  end

  -- No room for the filter buttons, or they are switched off: what is missing in the list has to be
  -- said.
  function Bars.hidden_kinds(y)
    local count = 0
    for _, kind in ipairs(panel.KINDS) do
      if panel.hidden[kind.id] then
        count = count + 1
      end
    end
    if count == 0 then
      return y
    end
    local h = px(22)
    draw_bar(y, h, COLOR.le_band, COLOR.le_edge)
    local w = U.width("Show All", SMALL_TEXT_SIZE) + px(16)
    local text = count
      .. (count == 1 and " kind of event is hidden" or " kinds of events are hidden")
    U.text(text, px(10), y, U.w - w - px(22), h - 1, SMALL_TEXT_SIZE, COLOR.b_path)
    local x, top, button_height = U.w - px(EDGE) - w, y + px(3), px(15)
    local mouse = U.hit("show_all", x, top, w, button_height)
    U.box(x, top, w, button_height, px(RADIUS), COLOR.b_button)
    if mouse.over then
      draw_hover(x, top, w, button_height, 0.08)
    end
    U.text("Show All", x, top, w, button_height, SMALL_TEXT_SIZE, COLOR.b_text, "c")
    if mouse.click then
      Menus.show_all_events()
    end
    return y + h
  end

  -- ---------------- Creating ----------------

  local CREATE_TIPS = {
    event = "Create an event at the playhead",
    marker = "Create a marker at the playhead, on the nearest bar line",
    tempo = "Create a tempo change at the playhead",
    signature = "Create a time signature at the bar of the playhead",
  }
  local MARKER_KINDS = { { "marker", "Marker" }, { "area", "Arrangement Marker" } }

  -- Which kind of event the button + makes.
  local function draw_event_kind(x, y, w, is_off)
    local kind = panel.kind_by_id(panel.new_event_kind)
    local text = kind.name
    if kind.id == "text" or U.width(text, TEXT_SIZE) > w - px(POPUP_MARGINS) then
      text = kind.short
    end
    popup_button("create_kind", x, y, w, text, "What + creates", is_off, function()
      local choices = {}
      for i, choice in ipairs(panel.KINDS) do
        choices[i] = { choice.id, choice.id == "text" and "Text" or choice.name }
      end
      return choice_entries(choices, panel.new_event_kind, function(id)
        panel.new_event_kind = id
        panel.save_setting("create", id)
      end)
    end)
  end

  -- The grids that can be chosen as {quarter notes, name}, and the name of the current one.
  local function grid_choices()
    local choices, current_name = {}, ""
    for _, grid in ipairs(Data.grids()) do
      local name, size = grid[1], grid[2]
      if size > 0 then
        choices[#choices + 1] = { size, name }
        if abs(size - panel.grid) < 1e-6 then
          current_name = name
        end
      end
    end
    return choices, current_name
  end

  -- The grid for the button Q, between left and right.
  local function draw_grid(left, right, y, is_off)
    local choices, name = grid_choices()
    local w = min(px(118), right - (left + px(GAP)))
    local x = right - w
    local title_width = U.width("Quantize:", TEXT_SIZE)
    if x - left > title_width + px(14) then
      local title_x, h = x - title_width - px(6), px(BUTTON_HEIGHT)
      U.text("Quantize:", title_x, y, title_width + 2, h, TEXT_SIZE, COLOR.le_title)
    end
    if U.width(name, TEXT_SIZE) > w - px(POPUP_MARGINS) then
      -- without the word "Note", triplets with a T
      name = name:gsub(" Note", ""):gsub("Triplet %((.-)%)", "T"):gsub(" T$", "T")
    end
    popup_button("grid", x, y, w, name, "The grid for Q", is_off, function()
      return choice_entries(choices, panel.grid, function(size)
        panel.grid = size
        panel.save_setting("grid", size)
      end)
    end)
  end

  -- For events: their kind, the grid and the button that quantizes.
  local function draw_event_tools(x, y)
    local is_off = panel.list() == "regions"
    local kind_width = min(px(104), (U.w - px(2 * EDGE + 2 * BUTTON_WIDTH + 3 * GAP)) // 2)
    draw_event_kind(x, y, kind_width, is_off)
    local quantize_x = U.w - px(EDGE + BUTTON_WIDTH)
    local tip = "Quantize the selected events, or all"
    if button("quantize", quantize_x, y, { text = "Q" }, tip, is_off and "off" or nil) then
      Edits.quantize()
    end
    draw_grid(x + kind_width, quantize_x - px(GAP), y, is_off)
  end

  -- Which kind of marker the button + makes.
  local function draw_marker_kind(x, y)
    local w = min(px(150), U.w - x - px(EDGE))
    local text = panel.new_marker_kind == "area" and "Arrangement Marker" or "Marker"
    local tip = "What + creates. An arrangement marker takes the length of the cycle, or eight bars"
    popup_button("create_kind", x, y, w, text, tip, false, function()
      return choice_entries(MARKER_KINDS, panel.new_marker_kind, function(kind)
        panel.new_marker_kind = kind
        U.dirty = true
      end)
    end)
  end

  -- The button that creates, and what belongs to it.
  function Bars.create(y)
    draw_bar(y, px(BAR_HEIGHT))
    local x, top = px(EDGE), y + px(BUTTON_TOP)
    local state = panel.list() == "regions" and "off" or nil
    if button("create", x, top, { icon = "b_plus" }, CREATE_TIPS[panel.page], state) then
      Edits.create()
    end
    x = x + px(BUTTON_WIDTH + GAP)
    if panel.page == "event" then
      draw_event_tools(x, top)
    elseif panel.page == "marker" then
      draw_marker_kind(x, top)
    end
    return y + px(BAR_HEIGHT)
  end

  -- ---------------- The line at the bottom ----------------

  local ROW_NAMES = { regions = "Region", marker = "Marker" }

  local function count_selected()
    if panel.list() == "regions" and not panel.selected_tracks_only then
      return r.CountSelectedMediaItems(0)
    end
    return #Rows.selected()
  end

  -- The name of the open region, and how many lines there are.
  function Bars.foot()
    local h = px(Bars.FOOT_HEIGHT)
    local y = U.h - h
    U.rect(0, y, U.w, h, COLOR.b_foot)
    U.rect(0, y, U.w, 1, COLOR.b_line)
    local count, selected = #panel.rows, count_selected()
    local text = count .. " " .. (ROW_NAMES[panel.list()] or "Event")
    if count ~= 1 then
      text = text .. "s"
    end
    if selected > 1 then
      text = selected .. " of " .. text
    end
    local text_width =
      U.text(text, px(EDGE), y + 1, U.w - px(2 * EDGE), h - 1, TEXT_SIZE, COLOR.b_path, "r")
    if panel.list() == "events" and Rows.is_item(panel.region.item) then
      local name = Data.region_name({ it = panel.region.item, take = panel.region.take })
      if name == "" then
        name = "No name"
      end
      local width = U.w - px(28) - text_width
      U.text(name, px(EDGE), y + 1, width, h - 1, TEXT_SIZE, COLOR.b_path)
    end
  end

  return Bars
end
