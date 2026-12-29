-- The window "Bounce Regions in Place", after the one of Logic 13. Control+B (Super+B) opens and
-- closes it. This is only the window; what the bounce does is in reapertino_bounce.lua. Until OK is
-- pressed it changes nothing, neither the project nor what is remembered. While REAPER renders the
-- window is away; when the bounce was stopped it comes back with the reason.
--
-- Keys: what is typed goes to the name. Enter: OK, Escape: Cancel, Tab and Shift+Tab walk through
-- the fields, arrows choose within one, Space presses the one with the blue ring.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Bounce = dofile(HERE .. "reapertino_bounce.lua")

-- what is selected, see Selection.look in reapertino_bounce_selection.lua; or nil and why
local selection, why_nothing = Bounce.look()

local function has_message(name)
  return r.GetExtState("ReaPertinoLive", "panel_bounce_" .. name) ~= ""
end
-- with a message the window was open, and the command closes it
if not selection and not has_message("end") and not has_message("key") then
  Bounce.core.tell(why_nothing)
  return
end

local ui = dofile(HERE .. "reapertino_ui.lua")
-- letters as large as in the inspector and the mixer
ui.em = true
local colors, mouse, KEY, px = ui.c, ui.mouse, ui.KEY, ui.px
local floor, max, min = math.floor, math.max, math.min
local DARK = ui.look.variant == "dark13"
local WHITE = { 255, 255, 255 }

local KEY_TAB, KEY_SPACE = 9, 32

-- ---------------- Sizes before scaling ----------------

local WIDTH, HEIGHT = 400, 370
-- the space at the sides; where the fields begin, their names end LABEL_GAP before it
local MARGIN, FIELD_X, LABEL_GAP = 16, 118, 8
local FIELD_HEIGHT, CHECK_HEIGHT = 24, 20
local TEXT_SIZE = 12
-- the squares and circles of the choices, and from there to their text
local MARK_SIZE, MARK_GAP = 14, 7
-- where each row begins
local ROW_Y = {
  name = 44,
  dest = 76,
  files = 104,
  source = 134,
  checks = 164,
  normalize = 272,
  buttons = 322,
}

-- ---------------- The choices ----------------

-- {value, text}
local DESTINATIONS = { { "new", "New Track" }, { "sel", "Selected Track" } }
local FILES = {
  { "one", "One File" },
  { "track", "One File per Track" },
  { "region", "One File per Region" },
}
local SOURCES = { { "leave", "Leave" }, { "mute", "Mute" }, { "delete", "Delete" } }
local NORMALIZE = {
  { "off", "Off" },
  { "over", "Overload Protection Only" },
  { "on", "On" },
}

-- why_off: the help text when it cannot be changed
local CHECKS = {
  {
    name = "outs",
    text = "Include Instrument Multi-Outputs",
    tip = "The other outputs of an instrument, which go to tracks of their own, are in the file as well",
    why_off = "The instrument has no other outputs",
  },
  {
    name = "bypass",
    text = "Bypass Effect Plug-ins",
    tip = "Without the effects of the track. An instrument stays on",
  },
  {
    name = "tail",
    text = "Add Effects Tail to File",
    tip = "The file goes on until reverb and echoes are silent",
  },
  {
    name = "tail_region",
    text = "Add Effects Tail to Region",
    tip = "The new region is as long as its file",
    why_off = "First add the tail to the file",
  },
  {
    name = "automation",
    text = "Include Volume/Pan Automation",
    tip = "Off: fader, pan and their automation are not in the file, the new track gets a copy",
    why_off = "Needed for one file out of several tracks and for the other outputs of an instrument",
  },
}

local SOURCE_TIPS = {
  leave = "The old regions stay as they are",
  mute = "The old regions are muted",
  delete = "The old regions are deleted. Undo brings them back",
}
local REPLACED = "The new region takes the place of the old one"
local REPLACED_TIPS = { leave = REPLACED, mute = REPLACED, delete = REPLACED }

-- ---------------- What the window shows ----------------

-- what the user has chosen, and what of it counts for this selection: see Bounce.fit
local options = Bounce.read()
local fitting = { no = {} }

local name = selection and Bounce.name(selection) or ""
-- somebody has typed the name, so it no longer follows the selection
local is_name_typed = false

-- the field with the blue ring
local focus = "name"
-- The fields in the order of Tab, and what the keys do with each: press() for Space, turn(distance)
-- for the arrows. Made anew with each drawing.
local fields, press_field, turn_field = {}, {}, {}

-- the corner of the window's content on the screen
local origin_x, origin_y = 0, 0

local function screen_x(x)
  return origin_x + px(x)
end

local function screen_y(y)
  return origin_y + px(y)
end

local function set_option(option, value)
  if options[option] ~= value then
    options[option] = value
    ui.dirty = true
  end
end

local function index_of(choices, value)
  for i, choice in ipairs(choices) do
    if choice[1] == value then
      return i
    end
  end
  return 1
end

-- ---------------- Fields ----------------

local function add_field(id, press, turn)
  fields[#fields + 1] = id
  press_field[id] = press
  turn_field[id] = turn
end

-- The blue ring around the field that has the keyboard.
local function draw_ring(id, x, y, w, h, radius)
  if focus ~= id then
    return
  end
  local d = max(2, px(2))
  ui.box(x - d, y - d, w + 2 * d, h + 2 * d, radius + d, colors.nt_ring)
end

local function lighter(color, change)
  return {
    min(255, color[1] + change),
    min(255, color[2] + change),
    min(255, color[3] + change),
  }
end

-- The colour of a button under the mouse. hit: see ui.hit
local function face(color, hit)
  if not hit.over then
    return color
  end
  return lighter(color, hit.held and -10 or 9)
end

-- The mouse on a field. A grey field still has its help text.
local function hit_field(id, is_live, x, y, w, h, tip)
  local hit = ui.hit(id, x, y, w, h, tip)
  return is_live and hit or {}
end

local function draw_text(text, x, y, w, h, color, align)
  ui.text(text, x, y, w, h, TEXT_SIZE, color, align)
end

local function draw_label(text, y)
  local w = px(FIELD_X - LABEL_GAP)
  draw_text(text, screen_x(0), y, w, px(FIELD_HEIGHT), colors.nt_text, "r")
end

-- style: {color, text_color}
local function draw_button(id, text, x, y, w, style, is_live, press)
  local h, radius = px(FIELD_HEIGHT), px(6)
  if is_live then
    add_field(id, press)
  end
  draw_ring(id, x, y, w, h, radius)
  local hit = hit_field(id, is_live, x, y, w, h)
  ui.box(x, y, w, h, radius, face(style.color, hit))
  draw_text(text, x, y, w, h, style.text_color, "c")
  if hit.click then
    press()
  end
end

-- A button that shows its value and opens a menu.
local function draw_popup(option, y, choices, tip)
  local x, w, h = screen_x(FIELD_X), px(WIDTH - FIELD_X - MARGIN), px(FIELD_HEIGHT)
  local radius, is_live = px(DARK and 12 or 6), not fitting.no[option]
  local chosen = index_of(choices, fitting[option])
  local function open_menu()
    local menu = {}
    for i, choice in ipairs(choices) do
      local value, text = choice[1], choice[2]
      menu[i] = {
        text,
        function()
          set_option(option, value)
        end,
        on = i == chosen,
      }
    end
    ui.menu(menu, x, y + h)
  end
  if is_live then
    add_field(option, open_menu, open_menu)
  end

  draw_ring(option, x, y, w, h, radius)
  local hit = hit_field(option, is_live, x, y, w, h, tip)
  ui.box(x, y, w, h, radius, is_live and face(colors.nt_popup, hit) or colors.nt_button)
  local text_color = is_live and colors.nt_text or colors.nt_off
  draw_text(choices[chosen][2], x + px(12), y, w - px(40), h, text_color)
  local icon_width = ui.size("updown")
  ui.icon("updown", x + w - px(11) - icon_width, y, icon_width, h, is_live and 0.95 or 0.4)
  if hit.press then
    mouse.held = nil
    open_menu()
  end
end

-- Circles in a row, one of them is chosen. is_off: value -> true for those that cannot be chosen.
-- tips: value -> help text.
local function draw_radios(option, y, choices, is_off, tips)
  local chosen = index_of(choices, fitting[option])
  local function turn(distance)
    local value = choices[max(1, min(#choices, chosen + distance))][1]
    if not is_off[value] then
      set_option(option, value)
    end
  end
  local function choose_next()
    for i = 1, #choices do
      local value = choices[(chosen + i - 1) % #choices + 1][1]
      if not is_off[value] then
        set_option(option, value)
        return
      end
    end
  end
  for i, choice in ipairs(choices) do
    if i ~= chosen and not is_off[choice[1]] then
      -- there is another one to choose
      add_field(option, choose_next, turn)
      break
    end
  end

  local x, h, size = screen_x(FIELD_X), px(FIELD_HEIGHT), px(MARK_SIZE)
  local circle_y = y + (h - size) // 2
  for i, choice in ipairs(choices) do
    local value, text = choice[1], choice[2]
    local is_chosen, is_live = i == chosen, not is_off[value]
    local w = size + px(MARK_GAP) + ui.width(text, TEXT_SIZE)
    if is_chosen then
      draw_ring(option, x, circle_y, size, size, size // 2)
    end
    local hit = hit_field(option .. "_" .. value, is_live, x, y, w, h, tips[value])
    local color = colors.nt_button
    if is_live then
      color = face(is_chosen and colors.nt_accent or colors.nt_check, hit)
    end
    ui.box(x, circle_y, size, size, size // 2, color)
    if is_chosen then
      -- the dot in the middle: an even number of pixels must be left around it
      local dot = px(6)
      dot = dot + (size - dot) % 2
      local edge = (size - dot) // 2
      local dot_color = is_live and WHITE or colors.nt_off
      ui.box(x + edge, circle_y + edge, dot, dot, dot // 2, dot_color)
    end
    local text_color = is_live and colors.nt_text or colors.nt_off
    draw_text(text, x + size + px(MARK_GAP), y, w, h, text_color)
    if hit.click then
      set_option(option, value)
    end
    x = x + w + px(18)
  end
end

local function draw_check(check, y)
  local option = check.name
  local is_on, is_live = fitting[option], not fitting.no[option]
  local x, h, size = screen_x(FIELD_X), px(CHECK_HEIGHT), px(MARK_SIZE)
  local w = size + px(MARK_GAP) + ui.width(check.text, TEXT_SIZE)
  local square_y = y + (h - size) // 2
  local function flip()
    set_option(option, not is_on)
  end
  if is_live then
    add_field(option, flip)
  end

  draw_ring(option, x, square_y, size, size, px(4))
  local tip = is_live and check.tip or check.why_off or check.tip
  local hit = hit_field(option, is_live, x, y, w, h, tip)
  local color = colors.nt_button
  if is_live then
    color = face(is_on and colors.nt_accent or colors.nt_check, hit)
  end
  ui.box(x, square_y, size, size, px(4), color)
  if is_on then
    ui.icon("nt_tick", x, square_y, size, size, is_live and 1 or 0.35)
  end
  local text_color = is_live and colors.nt_text or colors.nt_off
  draw_text(check.text, x + size + px(MARK_GAP), y, w, h, text_color)
  if hit.click then
    flip()
  end
end

-- ---------------- Actions ----------------

local function press_ok()
  if not selection then
    return
  end
  ui.finish(true)
  ui.say()
  local chosen, chosen_name = {}, name
  for option, value in pairs(options) do
    chosen[option] = value
  end
  ui.away(function()
    local ok, why = Bounce.go(chosen, chosen_name)
    if not ok then
      return why
    end
    Bounce.write(chosen)
    if #Bounce.lost > 0 then
      Bounce.core.tell("The new track has no send to " .. table.concat(Bounce.lost, ", "))
    end
  end)
end

local function restore_defaults()
  options = Bounce.normal()
  is_name_typed = false
  if selection then
    name = Bounce.name(selection)
  end
  ui.edit = nil
  ui.dirty = true
end

-- Tab: distance 1 or -1
local function walk(distance)
  ui.finish(true)
  local at = 1
  for i, id in ipairs(fields) do
    if id == focus then
      at = i
    end
  end
  focus = fields[(at - 1 + distance) % #fields + 1]
  ui.dirty = true
end

local handle_key

-- Opens the line for the name; it stays open as long as it has the keyboard. mark_all: the next
-- letter replaces the whole name.
local function type_name(mark_all)
  local function follow_typing(text)
    name = text
  end
  local function finish_typing(text)
    name, is_name_typed = text, true
  end
  ui.type("name", name, follow_typing, finish_typing)
  ui.edit.all = mark_all and name ~= ""
  ui.edit.keys = function(char)
    if char == KEY.enter or char == KEY.escape or char == KEY_TAB then
      return handle_key(char)
    end
  end
end

function handle_key(char)
  local SHIFT = 8 -- a bit of gfx.mouse_cap
  local turn = turn_field[focus]
  if char == KEY.escape and ui.said() then
    ui.say()
  elseif char == KEY.escape or ui.own_key(char, "BOUNCE_REGIONS") then
    ui.close()
  elseif char == KEY.enter then
    press_ok()
  elseif char == KEY_TAB then
    walk(floor(gfx.mouse_cap) & SHIFT ~= 0 and -1 or 1)
  elseif char == KEY_SPACE then
    if press_field[focus] then
      press_field[focus]()
    end
  elseif turn and (char == KEY.left or char == KEY.up) then
    turn(-1)
  elseif turn and (char == KEY.right or char == KEY.down) then
    turn(1)
  end
  return true
end

-- ---------------- Drawing ----------------

local function draw_name()
  local x, y = screen_x(FIELD_X), screen_y(ROW_Y.name)
  local w, h, radius = px(WIDTH - FIELD_X - MARGIN), px(FIELD_HEIGHT), px(6)
  draw_label("Name:", y)
  add_field("name", function() end)
  draw_ring("name", x, y, w, h, radius)
  if focus ~= "name" then
    ui.box(x - 1, y - 1, w + 2, h + 2, radius + 1, colors.nt_check)
  end
  ui.box(x, y, w, h, radius, colors.nt_field)

  local hit = ui.hit("name", x, y, w, h)
  if hit.press and not ui.edit then
    focus = "name"
    type_name(hit.double)
  elseif hit.double and ui.edit then
    ui.edit.all = name ~= ""
  end
  local text_x, text_w = x + px(8), w - px(16)
  if not ui.typing("name", text_x, y, text_w, h, TEXT_SIZE, colors.nt_text) then
    draw_text(name, text_x, y, text_w, h, colors.nt_text)
  end
end

local function draw_destination()
  local y, no = screen_y(ROW_Y.dest), fitting.no
  local selected_tip = "The files go to the track that is selected"
  if no.sel then
    selected_tip =
      "No track is selected that could play an audio file. One with an instrument cannot"
  elseif selection then
    local track = Bounce.target(#selection.tracks == 1 and selection.tracks[1] or nil)
    if track then
      local _, track_name = r.GetTrackName(track)
      selected_tip = "The files go to the selected track ("
        .. track_name
        .. "), through its fader and effects once more. Bounced regions on it are replaced"
    end
  end
  draw_label("Destination:", y)
  draw_radios("dest", y, DESTINATIONS, { sel = no.sel }, {
    new = "A new audio track below the selected one",
    sel = selected_tip,
  })
end

local function draw_source()
  local y = screen_y(ROW_Y.source)
  local is_off, tips = {}, SOURCE_TIPS
  if fitting.no.source then
    is_off, tips = { leave = true, mute = true, delete = true }, REPLACED_TIPS
  end
  draw_label("Source:", y)
  draw_radios("source", y, SOURCES, is_off, tips)
end

local function draw_buttons()
  local GAP = 8
  local y, w, right = screen_y(ROW_Y.buttons), px(76), screen_x(WIDTH - MARGIN)
  local plain = { color = colors.nt_button, text_color = colors.nt_text }
  local can_bounce = selection ~= nil
  local main = { color = colors.nt_button, text_color = colors.nt_off }
  if can_bounce then
    main = { color = colors.nt_accent, text_color = WHITE }
  end
  local left = screen_x(MARGIN)
  draw_button("restore", "Restore Defaults", left, y, px(124), plain, true, restore_defaults)
  draw_button("cancel", "Cancel", right - 2 * w - px(GAP), y, w, plain, true, ui.close)
  draw_button("ok", "OK", right - w, y, w, main, can_bounce, press_ok)
end

local function draw_edge()
  local d, w, h, color = max(1, px(1)), ui.w, ui.h, colors.nt_tile_edge
  ui.rect(0, 0, w, d, color)
  ui.rect(0, h - d, w, d, color)
  ui.rect(0, 0, d, h, color)
  ui.rect(w - d, 0, d, h, color)
end

local function draw()
  origin_x, origin_y = max(0, (ui.w - px(WIDTH)) // 2), max(0, (ui.h - px(HEIGHT)) // 2)
  fields, press_field, turn_field = {}, {}, {}
  if selection then
    fitting = Bounce.fit(options, selection)
  else
    fitting = { no = {} }
    for option, value in pairs(options) do
      fitting[option] = value
    end
  end

  ui.rect(0, 0, ui.w, ui.h, colors.nt_back)
  local title_w, title_h = px(WIDTH), px(30)
  ui.bold(
    "Bounce Regions in Place",
    origin_x,
    screen_y(4),
    title_w,
    title_h,
    13,
    colors.nt_text,
    "c"
  )
  if ui.said() then
    -- a message lies over the fields: it gets the mouse first
    ui.note_hit(screen_y(ROW_Y.buttons - 6))
  end

  -- in the order of Tab
  draw_name()
  draw_destination()
  local files_y, normalize_y = screen_y(ROW_Y.files), screen_y(ROW_Y.normalize)
  draw_label("Destination File:", files_y)
  local files_tip = fitting.no.files and "There is only one region" or nil
  draw_popup("files", files_y, FILES, files_tip)
  draw_source()
  for i, check in ipairs(CHECKS) do
    draw_check(check, screen_y(ROW_Y.checks + (i - 1) * CHECK_HEIGHT))
  end
  draw_label("Normalize:", normalize_y)
  draw_popup(
    "normalize",
    normalize_y,
    NORMALIZE,
    "Overload Protection Only: softer only when it would be too loud. On: always as loud as possible"
  )
  if not selection then
    -- the selection went away while the window was open
    local y = screen_y(ROW_Y.buttons - 24)
    draw_text(why_nothing, origin_x, y, px(WIDTH), px(18), colors.nt_warn, "c")
  end
  draw_buttons()
  ui.note_draw()
  draw_edge()

  if not press_field[focus] then
    focus = "name" -- the field with the ring has gone
  end
end

-- ---------------- In the background ----------------

-- The first time the whole name is marked: the next letter replaces it.
local was_name_open = false

local function step()
  if focus == "name" and not ui.edit and (ui.focused or not was_name_open) then
    type_name(not was_name_open or not is_name_typed)
    was_name_open = true
  end
end

-- What Bounce.look depends on, as one text.
local function selection_signature()
  local count = r.CountSelectedMediaItems(0)
  local parts = {
    tostring(r.EnumProjects(-1)),
    r.GetProjectStateChangeCount(0),
    count,
    tostring(r.GetSelectedTrack(0, 0)),
    tostring(r.GetSelectedMediaItem(0, 0)),
    tostring(r.GetSelectedMediaItem(0, max(0, count - 1))),
  }
  for i = 0, r.CountTracks(0) - 1 do
    local _, marquee = r.GetSetMediaTrackInfo_String(r.GetTrack(0, i), "P_RAZOREDITS", "", false)
    if marquee ~= "" then
      parts[#parts + 1] = i .. marquee
    end
  end
  return table.concat(parts, "|")
end

local last_signature

-- The window follows the selection. When this text changes it is drawn again.
local function signature()
  local now = selection_signature()
  if now == last_signature then
    return now
  end
  last_signature = now
  selection, why_nothing = Bounce.look()
  if selection and not is_name_typed then
    local new_name = Bounce.name(selection)
    if new_name ~= name then
      name = new_name
      ui.edit = nil
    end
  end
  return now
end

-- ---------------- Start ----------------

ui.run({
  name = "bounce",
  title = "Bounce Regions in Place",
  command = "BOUNCE_REGIONS",
  dialog = true,
  size = function()
    return WIDTH, HEIGHT
  end,
  draw = draw,
  signature = signature,
  key = handle_key,
  step = step,
})
