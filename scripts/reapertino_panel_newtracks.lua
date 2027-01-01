-- The New Tracks window, after the one of Logic 13: kinds of tracks as large tiles, below them the
-- details, at the bottom how many. Ctrl+Alt+N opens and closes it.
--
-- What it does stands in reapertino_newtracks.lua, drawing and mouse in reapertino_ui.lua. Until
-- Create is pressed it changes nothing, neither the project nor what is remembered.
--
-- Keys: Enter creates, Escape closes, the left and right arrows choose the kind, digits go to the
-- number, up and down count it, Tab and Shift+Tab walk through the fields, Space presses the one
-- with the blue ring.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local UI = dofile(HERE .. "reapertino_ui.lua")
local NewTracks = dofile(HERE .. "reapertino_newtracks.lua")
UI.em = true
local COLOR, KEY, px = UI.c, UI.KEY, UI.px
local floor, max, min = math.floor, math.max, math.min

-- ---------------- Sizes, in pixels at 100% ----------------

local WIDTH, MARGIN = 640, 16
local TILES_TOP, TILE_HEIGHT, TILE_GAP = 38, 104, 8
local TILE_WIDTH = (WIDTH - 2 * MARGIN - 3 * TILE_GAP) // 4
-- the line "Details", what stands below it, the last line
local DETAILS_LINE_TOP, DETAILS_LINE_HEIGHT = TILES_TOP + TILE_HEIGHT + 8, 26
local DETAILS_TOP, DETAILS_HEIGHT = DETAILS_LINE_TOP + DETAILS_LINE_HEIGHT, 152
local FOOTER_HEIGHT = 48
-- the details have two columns
local COLUMN_WIDTH = (WIDTH - 2 * MARGIN - 24) // 2
local FIELD_HEIGHT, CHECKBOX_HEIGHT = 24, 20
local BUTTON_WIDTH, BUTTON_GAP = 80, 8
-- places in a column of the details, from its top
local LABEL_Y, FIELD_Y = 12, 32
local ROW1_Y, ROW2_Y, ROW3_Y, ROW4_Y = 64, 84, 104, 124
local FONT_SIZE, TITLE_FONT_SIZE = 12, 13

local IS_DARK_LOOK = UI.look.variant == "dark13"
local TILE_RADIUS = IS_DARK_LOOK and 16 or 8
local POPUP_RADIUS = IS_DARK_LOOK and 12 or 6
local BUTTON_RADIUS = 6
local WHITE = { 255, 255, 255 }

-- ---------------- Other settings ----------------

local TILE_TITLES = {
  inst = "Software Instrument",
  pattern = "Pattern",
  audio = "Audio",
  midi = "External MIDI",
}
-- the fields with a menu: the arrows up and down open it
local MENU_FIELDS = { inst = true, input = true, out = true, dest = true, channel = true }

-- "Audio device configuration..."
local ACTION_AUDIO_DEVICE_SETTINGS = 40099

local KEY_TAB, KEY_BACKSPACE, KEY_SPACE, KEY_0, KEY_9 = 9, 8, 32, 48, 57
-- bits of gfx.mouse_cap
local CAP_CTRL, CAP_SHIFT, CAP_ALT = 4, 8, 16

-- seconds for the list of sounds, in one step and when Create waits for it
local SOUNDS_STEP, SOUNDS_WAIT_STEP = 0.004, 0.05

-- ---------------- What the window knows ----------------

local choices = NewTracks.read()
-- the text of the number, and whether the next digit replaces it
local number_text, number_marked = "1", true
-- the field with the blue ring
local focus = "number"
-- while tracks are made: the job of reapertino_newtracks.lua
local job
-- reapertino_sounds.lua: only when there are favorites in the library or one is chosen, else false.
-- nil: not looked for yet
local sounds
-- reapertino_plugins.lua, when its menu was opened
local plugins

-- where the content begins: in the middle when somebody has made the window larger
local content_x, content_y = 0, 0
-- the fields in the order of Tab, and what Space does with each
local tab_order, field_actions = {}, {}

local function track_count()
  return max(1, min(NewTracks.MAX_TRACKS, tonumber(number_text) or 1))
end

local function window_size()
  local details_height = choices.details and DETAILS_HEIGHT or 0
  return WIDTH, DETAILS_TOP + details_height + FOOTER_HEIGHT
end

local function to_x(x)
  return content_x + px(x)
end

local function to_y(y)
  return content_y + px(y)
end

-- ---------------- Fields ----------------

-- id: what Tab goes to. action: what Space does
local function add_field(id, action)
  tab_order[#tab_order + 1] = id
  field_actions[id] = action
end

local function draw_ring_around(x, y, w, h, radius)
  local distance = max(2, px(2))
  UI.box(
    x - distance,
    y - distance,
    w + 2 * distance,
    h + 2 * distance,
    radius + distance,
    COLOR.nt_ring
  )
end

-- the blue ring of the field with the keyboard
local function draw_focus_ring(id, x, y, w, h, radius)
  if focus == id and not job then
    draw_ring_around(x, y, w, h, radius)
  end
end

local function lighter(color, amount)
  return {
    min(255, color[1] + amount),
    min(255, color[2] + amount),
    min(255, color[3] + amount),
  }
end

-- the colour of something that can be pressed. mouse: what UI.hit returned
local function face_color(color, mouse, enabled)
  if not enabled or not mouse.over then
    return color
  end
  return lighter(color, mouse.held and -10 or 9)
end

local NO_MOUSE = {}

-- A button that opens a menu. make_menu: returns the list for UI.menu. enabled: nil is true
local function draw_popup(id, text, x, y, w, make_menu, enabled)
  local h, radius = px(FIELD_HEIGHT), px(POPUP_RADIUS)
  enabled = enabled ~= false
  local function open()
    UI.menu(make_menu(), x, y + h)
  end
  if enabled then
    add_field(id, open)
  end
  draw_focus_ring(id, x, y, w, h, radius)
  local mouse = enabled and UI.hit(id, x, y, w, h) or NO_MOUSE
  local color = enabled and face_color(COLOR.nt_popup, mouse, true) or COLOR.nt_button
  UI.box(x, y, w, h, radius, color)
  local text_color = enabled and COLOR.nt_text or COLOR.nt_off
  UI.text(text, x + px(12), y, w - px(40), h, FONT_SIZE, text_color)
  local arrows_w = UI.size("updown")
  UI.icon("updown", x + w - px(11) - arrows_w, y, arrows_w, h, enabled and 0.95 or 0.4)
  if mouse.press then
    UI.mouse.held = nil
    open()
  end
end

-- A checkbox for choices[key]. enabled: nil is true
local function draw_checkbox(key, text, x, y, enabled)
  enabled = enabled ~= false
  local box_size, h = px(14), px(CHECKBOX_HEIGHT)
  local w = box_size + px(7) + UI.width(text, FONT_SIZE)
  local box_y = y + (h - box_size) // 2
  local function toggle()
    choices[key] = not choices[key]
    UI.dirty = true
  end
  if enabled then
    add_field(key, toggle)
  end
  draw_focus_ring(key, x, box_y, box_size, box_size, px(4))
  local mouse = enabled and UI.hit(key, x, y, w, h) or NO_MOUSE
  local color = COLOR.nt_button
  if enabled then
    color = face_color(choices[key] and COLOR.nt_accent or COLOR.nt_check, mouse, true)
  end
  UI.box(x, box_y, box_size, box_size, px(4), color)
  if choices[key] then
    UI.icon("nt_tick", x, box_y, box_size, box_size, enabled and 1 or 0.35)
  end
  local text_color = enabled and COLOR.nt_text or COLOR.nt_off
  UI.text(text, x + box_size + px(7), y, w, h, FONT_SIZE, text_color)
  if mouse.click then
    toggle()
  end
end

local function draw_label(text, x, y)
  UI.text(text, x + px(1), y, px(COLUMN_WIDTH), px(16), FONT_SIZE, COLOR.nt_text)
end

-- ---------------- Menus ----------------
-- A menu is a list of {name, action, on = with a tick, sub = a menu, off = grey}, see UI.menu

local SEPARATOR = { "-" }

-- set: changes the choices
local function menu_item(name, is_chosen, set)
  local function choose()
    set()
    UI.dirty = true
  end
  return { name, choose, on = is_chosen }
end

-- puts the tick at the entry with this name, also in the menus inside
local function tick_entry(menu, name)
  for _, entry in ipairs(menu) do
    if entry.sub then
      tick_entry(entry.sub, name)
    elseif entry[1] == name then
      entry.on = true
    end
  end
end

-- the favorites of the library, when its list is there
local function favorites_menu()
  if not sounds then
    return {}
  end
  local favorites = {}
  for id in pairs(sounds.favorites()) do
    local sound = sounds.find(id)
    if sound then
      favorites[#favorites + 1] = sound
    end
  end
  table.sort(favorites, function(a, b)
    local a_name, b_name = a.name:lower(), b.name:lower()
    if a_name ~= b_name then
      return a_name < b_name
    end
    return a.id < b.id
  end)
  local menu = {}
  for i, sound in ipairs(favorites) do
    local inst = "sound:" .. sound.id
    menu[i] = menu_item(sound.name, choices.inst == inst, function()
      choices.inst, choices.inst_name = inst, sound.name
    end)
  end
  return menu
end

local function instrument_menu()
  plugins = plugins or dofile(HERE .. "reapertino_plugins.lua")
  local menu = {
    menu_item("Empty Channel Strip", choices.inst == "", function()
      choices.inst, choices.inst_name = "", ""
    end),
    SEPARATOR,
  }
  local favorites = favorites_menu()
  if #favorites > 0 then
    menu[#menu + 1] = { UI.look.library .. " Favorites", sub = favorites }
    menu[#menu + 1] = SEPARATOR
  end
  local all_instruments = plugins.menu(true, function(plugin)
    choices.inst, choices.inst_name = "fx:" .. plugin.name, plugin.short
    UI.dirty = true
  end)
  if choices.inst:find("^fx:") then
    tick_entry(all_instruments, choices.inst_name)
  end
  table.move(all_instruments, 1, #all_instruments, #menu + 1, menu)
  return menu
end

local function input_menu()
  local menu = {
    menu_item("No Input", choices.input < 0, function()
      choices.input = -1
    end),
    SEPARATOR,
  }
  local inputs = NewTracks.inputs(choices.stereo)
  -- the audio device is closed, or has none: the first one, as REAPER does it
  if #inputs == 0 then
    inputs = { { 0, NewTracks.channel_name("Input", 0, choices.stereo) } }
  end
  for _, input in ipairs(inputs) do
    local channel, name = input[1], input[2]
    menu[#menu + 1] = menu_item(name, choices.input == channel, function()
      choices.input = channel
    end)
  end
  return menu
end

local function hardware_output_menu(stereo)
  local menu = {}
  for _, output in ipairs(NewTracks.outputs(stereo)) do
    local channel, name = output[1], output[2]
    local is_chosen = choices.out == "hw"
      and choices.out_ch == channel
      and choices.out_stereo == stereo
    menu[#menu + 1] = menu_item(name, is_chosen, function()
      choices.out, choices.out_ch, choices.out_stereo = "hw", channel, stereo
    end)
  end
  return menu
end

local function output_menu()
  local menu = {
    menu_item(NewTracks.output_name({ out = "main" }), choices.out == "main", function()
      choices.out = "main"
    end),
    menu_item("No Output (sends only)", choices.out == "none", function()
      choices.out = "none"
    end),
    SEPARATOR,
  }
  local stereo_outputs, mono_outputs = hardware_output_menu(true), hardware_output_menu(false)
  if #stereo_outputs > 0 then
    menu[#menu + 1] = { "Hardware, Stereo", sub = stereo_outputs }
  end
  if #mono_outputs > 0 then
    menu[#menu + 1] = { "Hardware, Mono", sub = mono_outputs }
  end
  return menu
end

local function midi_destination_menu()
  local menu = {
    menu_item("No Destination", choices.dest < 0, function()
      choices.dest, choices.dest_name = -1, ""
    end),
    SEPARATOR,
  }
  local outputs = NewTracks.midi_outputs()
  for _, output in ipairs(outputs) do
    local number, name = output[1], output[2]
    menu[#menu + 1] = menu_item(name, choices.dest == number, function()
      choices.dest, choices.dest_name = number, name
    end)
  end
  if #outputs == 0 then
    menu[#menu + 1] = { "No MIDI outputs found", off = true }
  end
  return menu
end

local function midi_channel_menu()
  local menu = {}
  for channel = 0, 16 do
    local name = channel == 0 and "All" or tostring(channel)
    menu[#menu + 1] = menu_item(name, choices.channel == channel, function()
      choices.channel = channel
    end)
  end
  return menu
end

-- ---------------- Actions ----------------

-- The list of the library's sounds is still being read, and a favorite of it is needed.
local function wait_for_sounds()
  while sounds and sounds.version == 0 and not sounds.fault do
    if not sounds.step(SOUNDS_WAIT_STEP) then
      break
    end
  end
end

local function create()
  if job then
    return
  end
  UI.say()
  local wanted = {}
  for key, value in pairs(choices) do
    wanted[key] = value
  end
  if choices.inst:find("^sound:") and NewTracks.heavy(choices) then
    wait_for_sounds()
  end
  job = NewTracks.start(wanted, track_count(), sounds)
  -- something that loads is announced first: the window has to be painted once
  job.is_announced = not NewTracks.heavy(choices)
  UI.dirty = true
end

local function stop_or_close()
  if not job then
    UI.close()
    return
  end
  NewTracks.stop(job)
  UI.say(job.fault, true)
  job = nil
  number_marked, UI.dirty = true, true
end

local function choose_kind(kind)
  if not job and choices.kind ~= kind then
    choices.kind = kind
    UI.say()
    UI.dirty = true
  end
end

local function choose_next_kind(direction)
  local position
  for i, kind in ipairs(NewTracks.KINDS) do
    if kind == choices.kind then
      position = i
    end
  end
  choose_kind(NewTracks.KINDS[max(1, min(#NewTracks.KINDS, position + direction))])
end

local function change_number(amount)
  local number = max(1, min(NewTracks.MAX_TRACKS, track_count() + amount))
  number_text, number_marked = tostring(number), true
  UI.dirty = true
end

local function toggle_details()
  choices.details = not choices.details
  UI.dirty = true
end

local function open_device_settings()
  r.Main_OnCommand(ACTION_AUDIO_DEVICE_SETTINGS, 0)
  UI.mouse.held, UI.mouse.down = nil, false
  UI.dirty = true
end

local function toggle_input_stereo()
  local input_count = r.GetNumAudioInputs()
  if input_count == 1 then
    return
  end
  choices.stereo = not choices.stereo
  -- a pair begins with an odd input: 1-2, 3-4
  if choices.stereo and choices.input > 0 then
    choices.input = choices.input // 2 * 2
  end
  if choices.stereo and input_count > 0 and choices.input + 1 >= input_count then
    choices.input = 0
  end
  UI.dirty = true
end

-- ---------------- The tiles ----------------

local function draw_tile(index, kind)
  local x = to_x(MARGIN + (index - 1) * (TILE_WIDTH + TILE_GAP))
  local y, w, h, radius = to_y(TILES_TOP), px(TILE_WIDTH), px(TILE_HEIGHT), px(TILE_RADIUS)
  local mouse = job and NO_MOUSE or UI.hit("kind_" .. kind, x, y, w, h)
  local border, border_color, color
  if choices.kind == kind then
    draw_focus_ring("kind", x, y, w, h, radius)
    border, border_color = px(2), lighter(COLOR["nt_k_" .. kind], 25)
    color = COLOR.nt_tile
  else
    border, border_color = max(1, px(1)), COLOR.nt_tile_edge
    color = face_color(COLOR.nt_tile, mouse, true)
  end
  UI.box(x, y, w, h, radius, border_color)
  UI.box(x + border, y + border, w - 2 * border, h - 2 * border, radius - border, color)

  local picture = "nt_" .. kind
  UI.image(picture, x + (w - UI.size(picture)) // 2, y + px(14))
  local title_y, title_w = y + px(64), w - px(12)
  UI.bold(TILE_TITLES[kind], x + px(6), title_y, title_w, px(26), FONT_SIZE, COLOR.nt_text, "c")
  if mouse.press then
    choose_kind(kind)
  end
end

-- ---------------- The details ----------------

-- "Device: Scarlett 18i20" with an arrow that opens its settings
local function draw_device_line(x, y)
  local h = px(CHECKBOX_HEIGHT)
  local text = "Device: " .. (NewTracks.device() or "none")
  text = UI.shorten(text, FONT_SIZE, px(COLUMN_WIDTH - 24))
  local text_w = UI.width(text, FONT_SIZE)
  UI.text(text, x + px(1), y, text_w, h, FONT_SIZE, COLOR.nt_dim)

  local arrow_x, arrow_size = x + text_w + px(8), UI.size("nt_go")
  local arrow_y, radius = y + (h - arrow_size) // 2, arrow_size // 2 + 1
  add_field("device", open_device_settings)
  draw_focus_ring("device", arrow_x, arrow_y, arrow_size, arrow_size, radius)
  -- the arrow has holes: the ring must not shine through
  if focus == "device" and not job then
    UI.box(arrow_x, arrow_y, arrow_size, arrow_size, radius, COLOR.nt_details)
  end
  local tip = "Open the audio device settings"
  local mouse = UI.hit("device", arrow_x - px(4), y, arrow_size + px(8), h, tip)
  UI.icon("nt_go", arrow_x, y, arrow_size, h, mouse.over and 1 or 0.75)
  if mouse.click then
    open_device_settings()
  end
end

-- the right column: the same for all tracks with sound
local function draw_output_column(x, y)
  draw_label("Audio Output:", x, y + px(LABEL_Y))
  local name = NewTracks.output_name(choices)
  draw_popup("out", name, x, y + px(FIELD_Y), px(COLUMN_WIDTH), output_menu)
  if choices.out == "hw" then
    draw_checkbox("out_up", "Ascending", x, y + px(ROW1_Y), track_count() > 1)
    draw_device_line(x, y + px(ROW2_Y))
  else
    draw_device_line(x, y + px(ROW1_Y))
  end
end

local function draw_stereo_button(x, y, w)
  local h, radius = px(FIELD_HEIGHT), px(POPUP_RADIUS)
  local enabled = r.GetNumAudioInputs() ~= 1
  local mouse = NO_MOUSE
  if enabled then
    add_field("format", toggle_input_stereo)
  end
  draw_focus_ring("format", x, y, w, h, radius)
  if enabled then
    local tip = choices.stereo and "Stereo: click for mono" or "Mono: click for stereo"
    mouse = UI.hit("format", x, y, w, h, tip)
  end
  UI.box(x, y, w, h, radius, face_color(COLOR.nt_popup, mouse, enabled))
  UI.icon(choices.stereo and "i_stereo" or "i_mono", x, y, w, h, enabled and 0.95 or 0.4)
  if mouse.click then
    toggle_input_stereo()
  end
end

-- which inputs the tracks get, in words, behind "Ascending"
local function draw_input_range(x, y)
  local count = track_count()
  if choices.input < 0 or count == 1 or not choices.input_up then
    return
  end
  local with_input = NewTracks.enough(choices, count)
  local text, color
  if with_input < count then
    local words = with_input == 1 and "track gets" or "tracks get"
    text, color = ("only %d %s an input"):format(with_input, words), COLOR.nt_warn
  else
    local last_input = choices.input + (max(1, with_input) - 1) * (choices.stereo and 2 or 1)
    text = "to " .. NewTracks.channel_name("Input", last_input, choices.stereo)
    color = COLOR.nt_dim
  end
  local left = px(28) + UI.width("Ascending", FONT_SIZE)
  local w = px(COLUMN_WIDTH) - left
  UI.text(text, x + left, y, w, px(CHECKBOX_HEIGHT), FONT_SIZE, color)
end

local function draw_audio_details(left, right, y)
  draw_label("Audio Input:", left, y + px(LABEL_Y))
  local field_y, stereo_w, gap = y + px(FIELD_Y), px(30), px(6)
  draw_stereo_button(left, field_y, stereo_w)
  local input_x, input_w = left + stereo_w + gap, px(COLUMN_WIDTH) - stereo_w - gap
  draw_popup("input", NewTracks.input_name(choices), input_x, field_y, input_w, input_menu)
  local has_input = choices.input >= 0
  draw_checkbox("input_up", "Ascending", left, y + px(ROW1_Y), has_input and track_count() > 1)
  draw_input_range(left, y + px(ROW1_Y))
  draw_checkbox("audio_library", "Open " .. UI.look.library, left, y + px(ROW2_Y))
  draw_checkbox("monitor", "Input Monitoring", left, y + px(ROW3_Y), has_input)
  draw_checkbox("arm", "Record Enable", left, y + px(ROW4_Y), has_input)
  draw_output_column(right, y)
end

local function draw_midi_details(left, right, y)
  local field_y, w = y + px(FIELD_Y), px(COLUMN_WIDTH)
  local has_destination = choices.dest >= 0
  draw_label("MIDI Destination:", left, y + px(LABEL_Y))
  local destination = has_destination and choices.dest_name or "No Destination"
  draw_popup("dest", destination, left, field_y, w, midi_destination_menu)

  draw_label("MIDI Channel:", right, y + px(LABEL_Y))
  local channel = choices.channel == 0 and "All" or tostring(choices.channel)
  draw_popup("channel", channel, right, field_y, w, midi_channel_menu, has_destination)
  local can_ascend = has_destination and choices.channel > 0 and track_count() > 1
  draw_checkbox("channel_up", "Ascending", right, y + px(ROW1_Y), can_ascend)
end

local function draw_instrument_details(left, right, y)
  draw_label("Instrument:", left, y + px(LABEL_Y))
  local instrument = choices.inst == "" and "Empty Channel Strip" or choices.inst_name
  draw_popup("inst", instrument, left, y + px(FIELD_Y), px(COLUMN_WIDTH), instrument_menu)
  draw_checkbox("library", "Open " .. UI.look.library, left, y + px(ROW1_Y))
  draw_output_column(right, y)
end

local function draw_details_line()
  local x, y, h = to_x(MARGIN), to_y(DETAILS_LINE_TOP), px(DETAILS_LINE_HEIGHT)
  add_field("details", toggle_details)
  local text_w = px(20) + UI.width("Details", FONT_SIZE)
  local ring_x, ring_y, ring_w, ring_h = to_x(MARGIN - 2), y + px(4), text_w + px(4), px(18)
  draw_focus_ring("details", ring_x, ring_y, ring_w, ring_h, px(4))
  if focus == "details" and not job then
    UI.box(ring_x, ring_y, ring_w, ring_h, px(4), COLOR.nt_back)
  end
  local mouse = job and NO_MOUSE or UI.hit("details", ring_x, y, text_w + px(8), h)
  UI.icon(choices.details and "down" or "right", x, y, px(12), h, mouse.over and 1 or 0.8)
  UI.text("Details", to_x(MARGIN + 20), y, px(80), h, FONT_SIZE, COLOR.nt_text)
  if mouse.click then
    toggle_details()
  end
end

local function draw_details()
  local y, h = to_y(DETAILS_TOP), px(DETAILS_HEIGHT)
  UI.rect(0, y, UI.w, h, COLOR.nt_details)
  -- nothing can be changed while it loads: no place is left for the mouse
  if job then
    UI.clip(-9, -9, 1, 1)
  end
  local left, right = to_x(MARGIN), to_x(WIDTH - MARGIN - COLUMN_WIDTH)
  if choices.kind == "audio" then
    draw_audio_details(left, right, y)
  elseif choices.kind == "midi" then
    draw_midi_details(left, right, y)
  else
    draw_instrument_details(left, right, y)
  end
  UI.clip()
  if job then
    UI.rect(0, y, UI.w, h, COLOR.nt_details, 0.5)
  end
end

-- ---------------- The last line ----------------

local function progress_text()
  local what = "Creating tracks"
  if job.waiting then
    what = "Waiting for its project"
  elseif NewTracks.heavy(choices) then
    what = "Loading " .. choices.inst_name
  end
  return ("%s (%d of %d)…"):format(what, min(job.count, job.done + 1), job.count)
end

local function draw_progress(x, y, w)
  UI.text(progress_text(), x, y - px(3), w, px(18), FONT_SIZE, COLOR.nt_text)
  local bar_y, bar_h, radius = y + px(18), px(4), px(2)
  UI.box(x, bar_y, w, bar_h, radius, COLOR.nt_button)
  local done_w = max(px(4), w * job.done // job.count)
  UI.box(x, bar_y, done_w, bar_h, radius, COLOR.nt_accent)
end

local function draw_number_field(x, y, w, h)
  local has_focus = focus == "number"
  add_field("number", function() end)
  draw_focus_ring("number", x, y, w, h, px(BUTTON_RADIUS))
  if not has_focus then
    UI.box(x - 1, y - 1, w + 2, h + 2, px(BUTTON_RADIUS) + 1, COLOR.nt_check)
  end
  UI.box(x, y, w, h, px(BUTTON_RADIUS), COLOR.nt_field)

  local mouse = UI.hit("number", x - px(2), y, w + px(4), h)
  local text_w = UI.width(number_text, FONT_SIZE)
  local text_x = x + (w - text_w) // 2
  -- measured: at 100% the 1 stands left in its width
  if number_text == "1" and px(1) == 1 then
    text_x = text_x + 1
  end
  if has_focus and number_marked and number_text ~= "" then
    UI.rect(text_x - px(1), y + px(5), text_w + px(2), h - px(10), COLOR.nt_mark)
  end
  UI.text(number_text, text_x, y, w, h, FONT_SIZE, COLOR.nt_text)
  if has_focus and not number_marked then
    local cursor_x = text_x + text_w
    if number_text ~= "" then
      cursor_x = cursor_x + px(1)
    end
    UI.rect(cursor_x, y + px(6), max(1, px(1)), h - px(12), COLOR.nt_text)
  end

  if mouse.press then
    focus, number_marked = "number", true
  end
  if mouse.wheel then
    change_number(UI.take_wheel() > 0 and 1 or -1)
  end
end

local function draw_number(y, h)
  local text, gap, field_w = "Number of tracks to create:", px(8), px(44)
  local text_w = UI.width(text, FONT_SIZE)
  -- both together stand in the middle between the left edge and the buttons
  local x = to_x(268) - (text_w + gap + field_w) // 2
  UI.text(text, x, y, text_w, h, FONT_SIZE, COLOR.nt_text)
  draw_number_field(x + text_w + gap, y, field_w, h)
end

-- place: 1 is the one at the right edge, 2 the one before it
local function draw_button(id, text, place, y, color, text_color, enabled, action)
  local w, h, radius = px(BUTTON_WIDTH), px(FIELD_HEIGHT), px(BUTTON_RADIUS)
  local x = to_x(WIDTH - MARGIN) - place * w - (place - 1) * px(BUTTON_GAP)
  if enabled then
    add_field(id, action)
  end
  draw_focus_ring(id, x, y, w, h, radius)
  local mouse = enabled and UI.hit(id, x, y, w, h) or NO_MOUSE
  UI.box(x, y, w, h, radius, face_color(color, mouse, enabled))
  UI.text(text, x, y, w, h, FONT_SIZE, text_color, "c")
  if mouse.click then
    action()
  end
end

local function draw_footer(top)
  local y = top + px(FOOTER_HEIGHT - FIELD_HEIGHT) // 2
  local grey, ink = COLOR.nt_button, COLOR.nt_text
  if job then
    local left, right = to_x(MARGIN), to_x(WIDTH - MARGIN)
    draw_progress(left, y, right - 2 * px(BUTTON_WIDTH) - px(BUTTON_GAP + 20) - left)
    draw_button("cancel", "Stop", 2, y, grey, ink, true, stop_or_close)
    draw_button("create", "Create", 1, y, grey, COLOR.nt_off, false, create)
  else
    draw_number(y, px(FIELD_HEIGHT))
    draw_button("cancel", "Cancel", 2, y, grey, ink, true, stop_or_close)
    draw_button("create", "Create", 1, y, COLOR.nt_accent, WHITE, true, create)
  end
end

-- ---------------- The window ----------------

local function draw_border()
  local line, color = max(1, px(1)), COLOR.nt_tile_edge
  UI.rect(0, 0, UI.w, line, color)
  UI.rect(0, UI.h - line, UI.w, line, color)
  UI.rect(0, 0, line, UI.h, color)
  UI.rect(UI.w - line, 0, line, UI.h, color)
end

local function draw()
  local w, h = window_size()
  content_x, content_y = max(0, (UI.w - px(w)) // 2), max(0, (UI.h - px(h)) // 2)
  tab_order, field_actions = {}, {}
  UI.rect(0, 0, UI.w, UI.h, COLOR.nt_back)
  local title = track_count() > 1 and "Create New Tracks" or "Create New Track"
  local title_y, title_h = to_y(4), px(30)
  UI.bold(title, content_x, title_y, px(WIDTH), title_h, TITLE_FONT_SIZE, COLOR.nt_text, "c")
  -- a message lies over the details: it gets the mouse first
  local footer_y = to_y(h - FOOTER_HEIGHT)
  if UI.said() then
    UI.note_hit(footer_y)
  end

  add_field("kind", function() end)
  for i, kind in ipairs(NewTracks.KINDS) do
    draw_tile(i, kind)
  end
  draw_details_line()
  if choices.details then
    draw_details()
  end
  draw_footer(footer_y)
  UI.note_draw()
  draw_border()
  -- the field with the ring has gone
  if not field_actions[focus] then
    focus = "number"
  end
end

-- ---------------- Keyboard ----------------

local function focus_next_field(direction)
  local position = 1
  for i, id in ipairs(tab_order) do
    if id == focus then
      position = i
    end
  end
  if number_text == "" then
    number_text = "1"
  end
  focus = tab_order[(position - 1 + direction) % #tab_order + 1]
  number_marked = true
end

local function type_digit(digit)
  if focus ~= "number" then
    focus, number_marked = "number", true
  end
  local text = number_marked and "" or number_text
  local number = floor(tonumber(text .. digit))
  if number == 0 then
    number_text = ""
  else
    number_text = tostring(min(number, NewTracks.MAX_TRACKS))
  end
  number_marked = false
end

local function delete_digit()
  number_text = number_marked and "" or number_text:sub(1, -2)
  number_marked = false
end

local function on_key(char)
  if char == KEY.escape or UI.own_key(char, "NEW_TRACKS") then
    if UI.said() and char == KEY.escape then
      UI.say()
    else
      stop_or_close()
    end
    return true
  end
  if job then
    return true
  end
  local modifiers = floor(gfx.mouse_cap)
  local is_digit = char >= KEY_0 and char <= KEY_9 and modifiers & (CAP_CTRL | CAP_ALT) == 0
  if char == KEY.enter then
    create()
  elseif char == KEY_TAB then
    focus_next_field(modifiers & CAP_SHIFT ~= 0 and -1 or 1)
  elseif char == KEY.left then
    choose_next_kind(-1)
  elseif char == KEY.right then
    choose_next_kind(1)
  elseif is_digit then
    type_digit(string.char(char))
  elseif (char == KEY_BACKSPACE or char == KEY.delete) and focus == "number" then
    delete_digit()
  elseif char == KEY.up or char == KEY.down then
    if focus == "number" then
      change_number(char == KEY.up and 1 or -1)
    elseif MENU_FIELDS[focus] then
      field_actions[focus]()
    end
  elseif char == KEY_SPACE and field_actions[focus] then
    field_actions[focus]()
  end
  return true
end

-- ---------------- Between two drawings ----------------

local function on_job_finished(finished)
  if finished.fault then
    UI.say(finished.fault, true)
    return
  end
  NewTracks.write(choices)
  if not finished.none_left then
    NewTracks.after(choices)
  end
  UI.close()
end

local function continue_job()
  if not job.is_announced then
    job.is_announced = true
    return
  end
  local was_waiting = job.waiting
  if NewTracks.step(job) then
    if not (was_waiting and job.waiting) then
      UI.dirty = true
    end
    return
  end
  local finished = job
  job = nil
  -- the next digit is a new number
  number_marked, UI.dirty = true, true
  on_job_finished(finished)
end

-- Sets sounds. false: it is not needed
local function find_sounds()
  sounds = false
  local file = io.open(r.GetResourcePath() .. "/Data/ReaPertino/favorites.txt")
  if file then
    file:close()
  end
  local sound_is_chosen = choices.inst:find("^sound:")
  if not file and not sound_is_chosen then
    return
  end
  local library = dofile(HERE .. "reapertino_sounds.lua")
  if next(library.favorites()) or sound_is_chosen then
    sounds = library
    sounds.scan(true)
  end
end

local function step()
  if job then
    continue_job()
  elseif sounds == nil then
    find_sounds()
  elseif sounds and sounds.version == 0 then
    -- the list of the last time is enough, the search for new sounds is the library's
    sounds.step(SOUNDS_STEP)
  end
end

-- the window is drawn anew when this changes
local function signature()
  return table.concat({
    NewTracks.output_name(choices),
    NewTracks.device() or "",
    r.GetNumAudioInputs(),
    r.GetNumAudioOutputs(),
  }, "|")
end

-- ended while it loads
r.atexit(function()
  if job then
    NewTracks.stop(job)
  end
end)

UI.run({
  name = "newtracks",
  title = "New Tracks",
  command = "NEW_TRACKS",
  dialog = true,
  size = window_size,
  draw = draw,
  signature = signature,
  key = on_key,
  step = step,
})
