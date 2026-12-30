-- The panel MIDI Transform, after the window of Logic: many notes change at once by a rule.
-- Control+9 opens and closes it. It floats at first and can be docked.
--
-- This is only the window. What can be chosen is in reapertino_transform_sets.lua, what happens to
-- the notes in reapertino_transform_engine.lua. Each button is one undo step, or none when nothing
-- changes; everything else here changes nothing in the project, except that a set of the user is
-- saved in it.
--
-- Values: drag a number up or down (Shift: finer), turn the wheel over it, or double-click and
-- type.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local Engine = dofile(HERE .. "reapertino_transform_engine.lua")
local Sets, Places = Engine.Sets, Engine.Places
-- letters as large as in the inspector and the mixer
U.em = true
local C, px, Mouse = U.c, U.px, U.mouse
local floor, max, min = math.floor, math.max, math.min
local DARK = U.look.variant == "dark13"
local WHITE = { 255, 255, 255 }

local SAVED, LIVE = "ReaPertino", "ReaPertinoLive"
-- what the panel had when it was closed, until REAPER quits: the project, preset, name, set
local LAST_SET = "TransformSet"
-- L.midi_transform leaves here that it was called from the piano roll
local SCOPE = "TransformScope"
-- the sets of the user, in the project: a line "name <tab> set" for each
local OWN_SETS = "transform_sets"

-- ---------------- Sizes before scaling ----------------

local WIDTH, HEIGHT = 640, 404
local MARGIN = 16
local FIELD_HEIGHT, VALUE_HEIGHT = 24, 22
local TEXT_SIZE, SMALL_SIZE = 12, 11
local COLUMN_GAP = 8
-- positions and lengths need more room than a number
local COLUMN_WIDTH = { position = 138, channel = 96, pitch = 100, velocity = 104, length = 138 }
local COLUMN_NAMES = {
  position = "Position",
  channel = "Channel",
  pitch = "Pitch",
  velocity = "Velocity",
  length = "Length",
}
-- where each row begins
local ROW_Y = {
  top = 12,
  conditions = 50,
  names = 72,
  condition = 90,
  line = 180,
  operations = 190,
  operation = 214,
  line_2 = 304,
  status = 312,
  buttons = 364,
}
local STATUS_HEIGHT = 16
local AREA_Y = { conditions = ROW_Y.condition, operations = ROW_Y.operation }

-- ---------------- What the panel knows ----------------

-- set           what is chosen, see reapertino_transform_sets.lua. set.name: a set of the user
-- wanted        "regions" or "editor", see Engine.takes
-- seed          of the random numbers that the next button uses
-- material      the notes as they were read last, see Engine.read
-- both, operate plans for the numbers that are shown, nil when they are out of date
-- report        what the last button did, until something else is chosen or changed
local state = { set = nil, wanted = "regions", seed = 1 }

local function new_seed()
  state.seed = floor(r.time_precise() * 1000) % 1000000007
end

-- After a change of the set or of the notes.
local function forget_plans()
  state.both, state.operate = nil, nil
  U.dirty = true
end

local function changed_set()
  state.report = nil
  forget_plans()
end

local function context()
  return Engine.context(state.material)
end

local function use_preset(id)
  state.set = Sets.new(id, context())
  changed_set()
end

local function use_empty_set()
  state.set = Sets.empty()
  changed_set()
end

-- ---------------- Sets of the user ----------------

-- list of {name, text}
local function own_sets()
  local _, saved = r.GetProjExtState(0, SAVED, OWN_SETS)
  local list = {}
  for name, text in saved:gmatch("([^\t\n]+)\t([^\n]*)") do
    list[#list + 1] = { name = name, text = text }
  end
  return list
end

local function write_own_sets(list)
  local lines = {}
  for i, entry in ipairs(list) do
    lines[i] = entry.name .. "\t" .. entry.text
  end
  r.SetProjExtState(0, SAVED, OWN_SETS, table.concat(lines, "\n"))
  r.MarkProjectDirty(0)
end

local function use_own_set(entry)
  state.set = Sets.from_text(entry.text)
  state.set.name = entry.name
  changed_set()
end

-- The same name again replaces the old set.
local function save_own_set(name)
  name = name:gsub("%s+", " "):match("^ ?(.-) ?$")
  if name == "" then
    return
  end
  local list, entry = own_sets(), nil
  for _, other in ipairs(list) do
    if other.name == name then
      entry = other
    end
  end
  if not entry then
    entry = { name = name }
    list[#list + 1] = entry
  end
  entry.text = Sets.as_text(state.set)
  write_own_sets(list)
  state.set.preset, state.set.name = nil, name
  U.dirty = true
end

local function delete_own_set(name)
  local list = {}
  for _, entry in ipairs(own_sets()) do
    if entry.name ~= name then
      list[#list + 1] = entry
    end
  end
  write_own_sets(list)
  state.set.name = nil
  U.dirty = true
end

-- ---------------- From one opening to the next ----------------

-- Which project is shown: the tab, and its file.
local function project_id()
  local project, file = r.EnumProjects(-1)
  return tostring(project) .. file
end

local function remember_set()
  local set = state.set
  local parts = { project_id(), set.preset or "", set.name or "", Sets.as_text(set) }
  r.SetExtState(LIVE, LAST_SET, table.concat(parts, "\t"), false)
end

local function first_set()
  local project, preset, name, text = r.GetExtState(LIVE, LAST_SET)
    :match("^([^\t]*)\t([^\t]*)\t([^\t]*)\t(.*)$")
  -- its places belong to the project
  if project == project_id() then
    state.set = Sets.from_text(text)
    state.set.preset = Sets.preset_name(preset) and preset or nil
    state.set.name = name ~= "" and name or nil
    return
  end
  use_preset(Sets.preset_name(preset) and preset or "humanize")
end

-- ---------------- Places on the screen ----------------

-- the corner of the content: in a larger window it stands in the middle
local origin_x, origin_y = 0, 0

local function screen_x(x)
  return origin_x + px(x)
end

local function screen_y(y)
  return origin_y + px(y)
end

-- Where a column begins and how wide it is, on the screen.
local function column_box(column)
  local x = MARGIN
  for _, other in ipairs(Sets.COLUMNS) do
    if other == column then
      break
    end
    x = x + COLUMN_WIDTH[other] + COLUMN_GAP
  end
  return screen_x(x), px(COLUMN_WIDTH[column])
end

-- ---------------- Widgets ----------------

local function lighter(color, change)
  return {
    max(0, min(255, color[1] + change)),
    max(0, min(255, color[2] + change)),
    max(0, min(255, color[3] + change)),
  }
end

-- The colour of a button under the mouse. hit: see U.hit
local function face(color, hit)
  if not hit.over then
    return color
  end
  return lighter(color, hit.held and -10 or 9)
end

-- A button that shows its value and opens a menu. is_quiet: the value is All or Thru, so the eye
-- goes to the others first. Returns true when it was pressed.
local function draw_popup(id, text, x, y, w, is_quiet, tip)
  local h = px(FIELD_HEIGHT)
  local hit = U.hit(id, x, y, w, h, tip)
  U.box(x, y, w, h, px(DARK and 12 or 6), face(is_quiet and C.nt_button or C.nt_popup, hit))
  local icon_width = U.size("updown")
  local text_x = x + px(11)
  local icon_x = x + w - px(9) - icon_width
  U.text(text, text_x, y, icon_x - text_x - px(3), h, TEXT_SIZE, is_quiet and C.nt_dim or C.nt_text)
  U.icon("updown", icon_x, y, icon_width, h, is_quiet and 0.6 or 0.95)
  if hit.press then
    Mouse.held = nil
    return true
  end
end

local function draw_button(id, text, x, y, w, style, tip, press)
  local h = px(FIELD_HEIGHT)
  local hit = style.is_live and U.hit(id, x, y, w, h, tip) or {}
  U.box(x, y, w, h, px(6), face(style.color, hit))
  U.text(text, x, y, w, h, TEXT_SIZE, style.text_color, "c")
  if hit.click then
    press()
  end
end

-- ---------------- Values as text ----------------

local PLACE_KINDS = { position = true, length = true, distance = true }

-- A place or a length in its four parts, and the size of each part in quarter notes. Lengths are
-- counted in the bars at the start of the project.
local function parts_of(kind, value)
  if kind == "position" then
    return Places.place(value)
  end
  return Places.length(0, value)
end

local function grid_name(value)
  for _, grid in ipairs(Engine.GRIDS) do
    if math.abs(grid.length - value) < 1e-6 then
      return grid.name
    end
  end
  return ("%.4g"):format(value)
end

local function value_as_text(kind, value)
  if PLACE_KINDS[kind] then
    return table.concat(parts_of(kind, value), " ")
  elseif kind == "pitch" then
    return Places.note_name(value)
  elseif kind == "factor" then
    return ("%.4f"):format(value)
  elseif kind == "grid" then
    return grid_name(value)
  elseif kind == "semitones" or kind == "steps" or kind == "channels" then
    return ("%+d"):format(value):gsub("^%+0$", "0")
  end
  return ("%d"):format(value)
end

-- A typed value, nil when it makes no sense.
local function value_from_text(kind, text)
  local value
  if PLACE_KINDS[kind] then
    local numbers = Places.numbers(text)
    if not numbers then
      return
    end
    value = kind == "position" and Places.from_place(numbers) or Places.from_length(0, numbers)
  elseif kind == "pitch" then
    value = Places.note_number(text)
  else
    value = tonumber((text:gsub(",", "."):gsub("^%s*%+", "")))
  end
  -- also no "nan" and no "inf"
  if value and value == value and math.abs(value) < math.huge then
    return Sets.clamp(kind, value)
  end
end

-- ---------------- Value fields ----------------

-- The number that is dragged: {id, start (its value then), steps}
local drag

-- What a value becomes after so many steps. part: 1 to 4 of a place
local function stepped(kind, value, part, steps)
  if kind == "position" then
    value = Places.step(value, part, steps)
  elseif PLACE_KINDS[kind] then
    local _, sizes = Places.length(0, value)
    value = value + steps * sizes[part]
  elseif kind == "factor" then
    -- without the dust of adding
    value = floor((value + steps * 0.01) * 10000 + 0.5) / 10000
  else
    value = value + steps
  end
  return Sets.clamp(kind, value)
end

-- How many steps a number goes for each pixel at 100 percent.
local function steps_per_pixel(kind, part)
  if PLACE_KINDS[kind] and part < 4 then
    return 0.15
  end
  return Mouse.shift and 0.1 or 0.5
end

local function set_value(rule, field, value)
  if rule[field] ~= value then
    rule[field] = value
    changed_set()
  end
end

local function type_value(id, kind, rule, field)
  U.type(id, value_as_text(kind, rule[field]), function(text)
    local value = value_from_text(kind, text)
    if value then
      set_value(rule, field, value)
    end
  end)
end

-- The mouse on a number, or on one part of a place.
local function answer_number(id, line_id, kind, rule, field, part, box)
  local hit = U.hit(id, box.x, box.y, box.w, box.h, "Drag up or down, or double-click to type")
  if hit.double then
    drag = nil
    Mouse.held = nil
    type_value(line_id, kind, rule, field)
    return hit
  elseif hit.press then
    drag = { id = id, start = rule[field], steps = 0 }
  elseif hit.wheel then
    local wheel = U.take_wheel()
    set_value(rule, field, stepped(kind, rule[field], part, wheel > 0 and 1 or -1))
  end
  if hit.held and hit.moved and drag and drag.id == id then
    local steps = floor(-hit.dy / U.k * steps_per_pixel(kind, part) + 0.5)
    if steps ~= drag.steps then
      drag.steps = steps
      set_value(rule, field, stepped(kind, drag.start, part, steps))
    end
  end
  if hit.release then
    drag = nil
  end
  return hit
end

local function draw_grid_popup(id, rule, field, x, y, w)
  if draw_popup(id, grid_name(rule[field]), x, y, w, false, "The step of the grid") then
    local menu = {}
    for i, grid in ipairs(Engine.GRIDS) do
      menu[i] = {
        grid.name,
        function()
          set_value(rule, field, grid.length)
        end,
        on = math.abs(grid.length - rule[field]) < 1e-6,
      }
    end
    U.menu(menu, x, y + px(FIELD_HEIGHT))
  end
end

local function draw_value(id, kind, rule, field, x, y, w)
  if kind == "grid" then
    return draw_grid_popup(id, rule, field, x, y, w)
  end
  local h = px(VALUE_HEIGHT)
  U.box(x, y, w, h, px(5), C.nt_field)
  local inner_x, inner_w = x + px(6), w - px(12)
  if U.typing(id, inner_x, y, inner_w, h, TEXT_SIZE, C.nt_text, "c") then
    return
  end
  if not PLACE_KINDS[kind] then
    local box = { x = x, y = y, w = w, h = h }
    local hit = answer_number(id, id, kind, rule, field, nil, box)
    local color = (hit.over or hit.held) and WHITE or C.nt_text
    U.text(value_as_text(kind, rule[field]), inner_x, y, inner_w, h, TEXT_SIZE, color, "c")
    return
  end
  -- bar, beat, division and tick, each to be dragged by itself. The bar and the tick have the most
  -- digits
  local SHARES = { 0.3, 0.2, 0.2, 0.3 }
  local parts = parts_of(kind, rule[field])
  local part_x = inner_x
  for part, share in ipairs(SHARES) do
    local part_w = floor(inner_w * share)
    local box = { x = part_x, y = y, w = part_w, h = h }
    local hit = answer_number(id .. part, id, kind, rule, field, part, box)
    local color = (hit.over or hit.held) and WHITE or C.nt_text
    U.text(parts[part], part_x, y, part_w - px(5), h, TEXT_SIZE, color, "r")
    part_x = part_x + part_w
  end
end

-- ---------------- Conditions and operations ----------------

local TIPS = {
  conditions = "Which notes are taken. All conditions have to be met",
  operations = "What happens to the notes",
}

local function open_rule_menu(area, column, x, y)
  local rules = state.set[area]
  local menu = {}
  for i, choice in ipairs(Sets.choices(area, column)) do
    menu[i] = {
      choice.name,
      function()
        if rules[column].how ~= choice.id then
          rules[column] = Sets.rule(area, column, choice.id, context())
          changed_set()
        end
      end,
      on = rules[column].how == choice.id,
    }
  end
  if area == "conditions" and column == "position" then
    local left, right = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
    menu[#menu + 1] = { "-" }
    menu[#menu + 1] = {
      "Inside Locators",
      function()
        rules.position = { how = "inside", a = Places.qn(left), b = Places.qn(right) }
        changed_set()
      end,
      off = right <= left,
    }
  end
  U.menu(menu, x, y)
end

local function name_of(area, column, how)
  for _, choice in ipairs(Sets.choices(area, column)) do
    if choice.id == how then
      return choice.name
    end
  end
end

local function draw_rule(area, column)
  local rule = state.set[area][column]
  local x, w = column_box(column)
  local y = screen_y(AREA_Y[area])
  local id = area .. "_" .. column
  local is_quiet = rule.how == "all" or rule.how == "thru"
  if draw_popup(id, name_of(area, column, rule.how), x, y, w, is_quiet, TIPS[area]) then
    open_rule_menu(area, column, x, y + px(FIELD_HEIGHT))
    -- the rule may be another one now
    return
  end
  for i, kind in ipairs(Sets.kinds(area, column, rule.how)) do
    local field = i == 1 and "a" or "b"
    local value_y = y + px(FIELD_HEIGHT + 5 + (i - 1) * (VALUE_HEIGHT + 4))
    draw_value(id .. "_" .. field, kind, rule, field, x, value_y, w)
  end
end

-- ---------------- The top: preset and where to look ----------------

local function title_of_set()
  local set = state.set
  return set.name or Sets.preset_name(set.preset) or "No Preset"
end

local function open_preset_menu(x, y)
  local set, menu = state.set, {}
  for _, preset in ipairs(Sets.PRESETS) do
    menu[#menu + 1] = {
      preset.name,
      function()
        use_preset(preset.id)
      end,
      on = not set.name and set.preset == preset.id,
    }
  end
  menu[#menu + 1] = { "-" }
  menu[#menu + 1] = { "No Preset", use_empty_set, on = not set.name and not set.preset }
  local own = own_sets()
  if #own > 0 then
    menu[#menu + 1] = { "-" }
  end
  for _, entry in ipairs(own) do
    menu[#menu + 1] = {
      entry.name,
      function()
        use_own_set(entry)
      end,
      on = set.name == entry.name,
    }
  end
  menu[#menu + 1] = { "-" }
  menu[#menu + 1] = {
    "Save Transform Set...",
    function()
      U.type("preset", set.name or "New Transform Set", save_own_set)
      U.focus()
    end,
  }
  if set.name then
    menu[#menu + 1] = {
      "Delete Transform Set",
      function()
        delete_own_set(set.name)
      end,
    }
  end
  U.menu(menu, x, y)
end

local function draw_preset()
  local label_w = px(52)
  local x, y, h = screen_x(MARGIN), screen_y(ROW_Y.top), px(FIELD_HEIGHT)
  U.text("Preset:", x, y, label_w, h, TEXT_SIZE, C.nt_text)
  x = x + label_w
  local w = px(240)
  if U.edit and U.edit.id == "preset" then
    U.box(x - px(2), y - px(2), w + px(4), h + px(4), px(8), C.nt_ring)
    U.box(x, y, w, h, px(6), C.nt_field)
    U.typing("preset", x + px(8), y, w - px(16), h, TEXT_SIZE, C.nt_text)
  elseif
    draw_popup(
      "preset",
      title_of_set(),
      x,
      y,
      w,
      false,
      "What to do: a preset or a set of your own"
    )
  then
    open_preset_menu(x, y + h)
  end
end

-- Two buttons side by side: the one that counts is blue. The other one is grey when there is
-- nothing in it.
local function draw_scope()
  local choices = {
    { "regions", "Selected Regions", "The notes of the selected MIDI regions" },
    { "editor", "Piano Roll", "The notes of the regions that are open in the piano roll" },
  }
  local widths = { px(124), px(88) }
  local h, y = px(FIELD_HEIGHT), screen_y(ROW_Y.top)
  local x = screen_x(WIDTH - MARGIN) - widths[1] - widths[2]
  for i, choice in ipairs(choices) do
    local id, text, tip = choice[1], choice[2], choice[3]
    local is_on, has_notes = state.material.scope == id, state.material.has[id]
    local hit = has_notes and U.hit("scope_" .. id, x, y, widths[i], h, tip) or {}
    local color = C.nt_button
    if is_on and has_notes then
      color = C.nt_accent
    end
    U.box(x, y, widths[i], h, px(6), face(color, hit), 1, i == 1 and "left" or "right")
    local text_color = C.nt_off
    if has_notes then
      text_color = is_on and WHITE or C.nt_text
    end
    U.text(text, x, y, widths[i], h, TEXT_SIZE, text_color, "c")
    if hit.click and state.wanted ~= id then
      state.wanted = id
      state.contents = nil
      state.report = nil
    end
    x = x + widths[i]
  end
end

-- ---------------- The numbers ----------------

local function counted(count, one, many)
  return ("%d %s"):format(count, count == 1 and one or many)
end

local function note_count()
  local count = 0
  for _, group in ipairs(state.material.groups) do
    for _, row in ipairs(group[1].rows) do
      count = count + (row.k == "note" and 1 or 0)
    end
  end
  return count
end

-- What stands in the way of some notes, as sentences.
local function add_warnings(sentences, plan)
  if plan.stays > 0 then
    sentences[#sentences + 1] = counted(plan.stays, "note stays", "notes stay")
      .. ": the new place is outside of the region."
  end
  if plan.behind > 0 then
    sentences[#sentences + 1] = counted(plan.behind, "note", "notes")
      .. " behind the end of the region: make it longer."
  end
end

-- Three lines: what the conditions take, what is selected already, and what is worth a warning or
-- what the last button did. Each {text, color}
local function status_lines()
  local material, both, operate = state.material, state.both, state.operate
  if material.regions == 0 then
    local text = "Select a MIDI region, or open one in the piano roll."
    if material.locked > 0 then
      text = "The region is locked."
    end
    return { { text, C.nt_warn } }
  end
  local lines = {
    {
      ("%s, %s: %d meet the conditions, %d would change"):format(
        counted(material.regions, "region", "regions"),
        counted(state.note_count, "note", "notes"),
        both.selected,
        both.changed
      ),
      C.nt_text,
    },
    {
      ("Selected now: %d, Operate Only would change %d"):format(operate.selected, operate.changed),
      C.nt_dim,
    },
  }
  if state.report then
    lines[3] = { state.report, C.nt_dim }
    return lines
  end
  local sentences = {}
  add_warnings(sentences, both)
  if material.locked > 0 then
    sentences[#sentences + 1] = counted(material.locked, "locked region is", "locked regions are")
      .. " left out."
  end
  if #sentences > 0 then
    lines[3] = { table.concat(sentences, " "), C.nt_warn }
  end
  return lines
end

local function draw_status()
  local x, w = screen_x(MARGIN), px(WIDTH - 2 * MARGIN)
  for i, line in ipairs(status_lines()) do
    local y = screen_y(ROW_Y.status + (i - 1) * STATUS_HEIGHT)
    U.text(line[1], x, y, w, px(STATUS_HEIGHT), SMALL_SIZE, line[2])
  end
end

-- ---------------- The three buttons ----------------

-- what: see Engine.plan
local function run(what)
  local step_name = what == "select" and "Select notes" or "MIDI Transform"
  local plan
  U.change(step_name, function()
    local has_changed
    has_changed, plan = Engine.apply(state.wanted, state.set, what, state.seed)
    return has_changed
  end)
  if what == "select" then
    state.report = counted(plan.selected, "note is", "notes are") .. " selected."
  else
    local sentences = { counted(plan.changed, "note", "notes") .. " changed." }
    add_warnings(sentences, plan)
    state.report = table.concat(sentences, " ")
  end
  new_seed()
  state.contents = nil
  forget_plans()
end

local function draw_buttons()
  local y = screen_y(ROW_Y.buttons)
  local has_regions = state.material.regions > 0
  local plain = {
    color = C.nt_button,
    text_color = has_regions and C.nt_text or C.nt_off,
    is_live = has_regions,
  }
  local main = plain
  if has_regions then
    main = { color = C.nt_accent, text_color = WHITE, is_live = true }
  end
  local by_hand = plain
  if has_regions and state.operate.selected == 0 then
    by_hand = { color = C.nt_button, text_color = C.nt_off, is_live = false }
  end
  local buttons = {
    { "select", "Select Only", 108, plain, "Selects the notes that meet the conditions" },
    { "operate", "Operate Only", 116, by_hand, "Changes the notes that are selected already" },
    {
      "both",
      "Select and Operate",
      148,
      main,
      "Selects the notes that meet the conditions and changes them",
    },
  }
  local x = screen_x(WIDTH - MARGIN)
  for i = #buttons, 1, -1 do
    local what, text, width, style, tip = table.unpack(buttons[i])
    x = x - px(width)
    draw_button(what, text, x, y, px(width), style, tip, function()
      run(what)
    end)
    x = x - px(8)
  end
end

-- ---------------- Drawing ----------------

local function draw_line(y)
  U.rect(screen_x(MARGIN), screen_y(y), px(WIDTH - 2 * MARGIN), max(1, px(1)), C.nt_tile_edge)
end

-- Not every system draws a frame around a window.
local function draw_edge()
  local d, w, h = max(1, px(1)), U.w, U.h
  U.rect(0, 0, w, d, C.nt_tile_edge)
  U.rect(0, h - d, w, d, C.nt_tile_edge)
  U.rect(0, 0, d, h, C.nt_tile_edge)
  U.rect(w - d, 0, d, h, C.nt_tile_edge)
end

local function draw_heading(text, y)
  U.bold(text, screen_x(MARGIN), screen_y(y), px(WIDTH - 2 * MARGIN), px(18), TEXT_SIZE, C.nt_text)
end

local function make_plans()
  state.both = state.both or Engine.plan(state.material, state.set, "both", state.seed)
  state.operate = state.operate or Engine.plan(state.material, state.set, "operate", state.seed)
end

local function draw()
  origin_x = max(0, (U.w - px(WIDTH)) // 2)
  origin_y = max(0, (U.h - px(HEIGHT)) // 2)
  U.rect(0, 0, U.w, U.h, C.nt_back)
  make_plans()

  draw_preset()
  draw_scope()
  draw_heading("Select by Conditions", ROW_Y.conditions)
  for _, column in ipairs(Sets.COLUMNS) do
    local x, w = column_box(column)
    local names_y = screen_y(ROW_Y.names)
    U.text(COLUMN_NAMES[column], x, names_y, w, px(16), SMALL_SIZE, C.nt_dim, "c")
    draw_rule("conditions", column)
  end
  draw_line(ROW_Y.line)
  draw_heading("Operations on Selected Notes", ROW_Y.operations)
  for _, column in ipairs(Sets.COLUMNS) do
    draw_rule("operations", column)
  end
  draw_line(ROW_Y.line_2)
  if not state.both or not state.operate then
    -- a value was changed in this pass: the numbers follow at once
    make_plans()
  end
  draw_status()
  draw_buttons()
  draw_edge()
end

-- ---------------- In the background ----------------

-- What the notes depend on, as one text.
local function contents_now()
  local takes, scope, has = Engine.takes(state.wanted)
  local parts = {
    tostring(r.EnumProjects(-1)),
    r.GetProjectStateChangeCount(0),
    scope,
    tostring(has.regions),
    tostring(has.editor),
  }
  for _, take in ipairs(takes) do
    parts[#parts + 1] = tostring(take)
  end
  return table.concat(parts, " ")
end

local next_read_time = 0

-- Many notes are not read again and again while faders move: after reading, the panel rests six
-- times as long as that took.
local function read_when_changed()
  local started = r.time_precise()
  if state.contents and started < next_read_time then
    return
  end
  local contents = contents_now()
  if contents == state.contents then
    return
  end
  if state.contents then
    -- somebody else has changed something
    state.report = nil
  end
  state.contents = contents
  state.material = Engine.read(state.wanted)
  state.note_count = note_count()
  forget_plans()
  local finished = r.time_precise()
  next_read_time = finished + 6 * (finished - started)
end

-- Not before the window is there: a second start of this script only closes the first one, and must
-- not write down its own set as the last one.
local function begin()
  new_seed()
  read_when_changed()
  first_set()
  r.atexit(remember_set)
end

-- The panel is drawn again when this text is another one. Asked for before the first drawing.
local function signature()
  if state.set then
    read_when_changed()
  else
    begin()
  end
  local left, right = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  return ("%s %.6f %.6f"):format(state.contents, left, right)
end

-- Is all of a window of this size, with its corner where it is now, on the screen?
local function is_on_screen(w, h)
  local x, y = gfx.clienttoscreen(0, 0)
  local x2, y2 = gfx.clienttoscreen(w, h)
  local center_x, center_y = floor((x + x2) / 2), floor((y + y2) / 2)
  local left, top, right, bottom =
    r.my_getViewport(0, 0, 0, 0, center_x, center_y, center_x + 1, center_y + 1, true)
  -- on macOS y grows upwards
  return min(x, x2) >= left
    and max(x, x2) <= right
    and min(y, y2) >= min(top, bottom)
    and max(y, y2) <= max(top, bottom)
end

-- How sharp the screen is, is known only when the window is open: then it has to be large enough for
-- that, too. All of it can be seen at first, in the middle if there is no other way.
local is_fitted = false
local function fit_window()
  if is_fitted then
    return
  end
  is_fitted = true
  local w, h = max(floor(gfx.w), px(WIDTH)), max(floor(gfx.h), px(HEIGHT))
  if not is_on_screen(w, h) then
    gfx.init("", w, h, 0, U.middle(w, h))
  elseif w > gfx.w or h > gfx.h then
    gfx.init("", w, h)
  end
end

-- A window of its own keeps the keyboard after a click and hands the keys on. Given back to the main
-- window, some window managers would still send the keys here, and REAPER takes them for others.
local function step()
  local is_docked = gfx.dock(-1) & 1 == 1
  U.keep = not is_docked or nil
  if not is_docked then
    fit_window()
  end
end

-- ---------------- Start ----------------

local scope = r.GetExtState(LIVE, SCOPE)
r.DeleteExtState(LIVE, SCOPE, false)
if scope ~= "" then
  state.wanted = scope
end

U.run({
  name = "transform",
  title = "MIDI Transform",
  command = "TRANSFORM",
  w = WIDTH,
  h = HEIGHT,
  dock = 2,
  float = true,
  draw = draw,
  signature = signature,
  step = step,
})
