-- The loops view of the library panel: "Loops | One-Shots", the head of the table, the player with
-- the picture of the sound, the volume, and what is shown when there are no loops yet.
local Library = ...
local r = reaper
local ui, Loops = Library.ui, Library.Loops
local state = Library.state
local DARK = Library.DARK
local colors, mouse, px = ui.c, ui.mouse, ui.px
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local BUTTON_WIDTH, BUTTON_HEIGHT = Library.BUTTON_WIDTH, Library.BUTTON_HEIGHT

-- pictures of gfx: the wave, and the whole panel (PAGE in reapertino_ui.lua)
local WAVE_PICTURE, PAGE_PICTURE = 7, 2
local SCREEN = -1

-- a notch of the mouse wheel on the volume
local VOLUME_STEP = 0.05

-- ---------------- Above the list ----------------

-- "Loops | One-Shots": only one of them, or both. Returns the height.
function Library.draw_loop_types(x0, y, w)
  local h = px(DARK and 33 or 29)
  ui.rect(x0, y, w, h, DARK and colors.b_list or colors.b_head)
  ui.rect(x0, y + h - 1, w, 1, DARK and { 15, 15, 15 } or colors.b_line)
  local loops_width = ui.width("Loops", 11) + px(16)
  local shots_width = ui.width("One-Shots", 11) + px(16)
  local total_width, height = loops_width + shots_width, px(19)
  local x, top = x0 + (w - total_width) // 2, y + (h - 1 - height) // 2
  ui.box(x, top, total_width, height, px(5), colors.lo_seg)
  for _, half in ipairs({
    { "loops", "Loops", loops_width, "Show only loops" },
    {
      "one-shots",
      "One-Shots",
      shots_width,
      "Show only one-shots: single hits and sounds without a tempo",
    },
  }) do
    local loop_type, title, width, tip = table.unpack(half)
    local is_chosen = state.loop_type == loop_type
    local hit = ui.hit("words_" .. loop_type, x, top, width, height, tip)
    if is_chosen then
      ui.box(x, top, width, height, px(5), colors.on)
    elseif hit.over then
      ui.box(x, top, width, height, px(5), colors.hover, 0.06)
    end
    local color = is_chosen and colors.on_text or colors.b_text
    ui.text(title, x, top, width, height, 11, color, "c")
    if hit.press then
      mouse.held = nil
      state.loop_type = is_chosen and "" or loop_type
      Library.setting("loops_what", state.loop_type)
      state.list_scroll = 0
      ui.dirty = true
    end
    x = x + width
  end
  return h
end

-- A click sorts by a column, a second one the other way round, a third one ends sorting.
local function sort_by_click(column)
  if state.loop_sort ~= column then
    Library.sort_loops_by(column, false)
  elseif not state.loop_sort_down then
    Library.sort_loops_by(nil, true)
  else
    Library.sort_loops_by("relevance", false)
  end
end

local HEAD_ICONS = { type = "b_grid", fav = "b_heart", mine = "b_person" }

-- The head of the table of loops. Returns its height.
function Library.draw_table_head(x0, y, w)
  local h = px(22)
  local inner_height = h - 1 -- without the line below
  ui.rect(x0, y, w, h, colors.lo_head)
  ui.rect(x0, y + inner_height, w, 1, colors.lo_rule)
  local type_width = px(24)
  local value_columns = Library.loop_table_columns(x0, w)
  local columns = {
    { "type", nil, x0, type_width },
    { "name", "Name", x0 + type_width, value_columns.right - x0 - type_width },
  }
  for i = #value_columns, 1, -1 do
    columns[#columns + 1] = value_columns[i]
  end
  for i, column in ipairs(columns) do
    local id, title, x, width = table.unpack(column, 1, 4)
    local is_sorted = state.loop_sort == id
    local hit = {}
    if id ~= "mine" then
      hit = ui.hit("head_" .. id, x, y, width, h, "Click: sort")
    end
    if i > 1 then
      ui.rect(x, y + (inner_height - px(12)) // 2, 1, px(12), colors.lo_rule)
    end
    if hit.over then
      ui.rect(x + 1, y, width - 1, inner_height, colors.hover, 0.05)
    end
    if title then
      local text_x = x + px(id == "name" and 5 or 6)
      local color = is_sorted and colors.title or colors.lo_head_text
      local text_width = ui.bold(title, text_x, y, width - px(7), inner_height, 10, color)
      if is_sorted and text_x + text_width + px(9) <= x + width then
        local arrow = state.loop_sort_down and "lo_down" or "lo_up"
        ui.icon(arrow, text_x + text_width + px(3), y, px(6), inner_height, 0.85)
      end
    else
      local icon_x, icon_width = x, width
      if id == "type" then
        icon_x, icon_width = x + px(8), px(13)
      end
      ui.icon(HEAD_ICONS[id], icon_x, y, icon_width, inner_height, is_sorted and 0.95 or 0.6)
    end
    if hit.press then
      mouse.held = nil
      sort_by_click(id)
    end
  end
  return h
end

-- ---------------- The picture of the sound ----------------

-- The loop that plays, else the chosen one.
local function loop_in_player()
  local playing = Loops.playing()
  if playing then
    return playing
  end
  local entry = Library.chosen_entry()
  return entry and entry.au and entry or nil
end

function Library.is_player_shown()
  local page = state.page
  return page == "loops" or (page == "all" or page == "loc") and loop_in_player() ~= nil
end

local function draw_notes(wave, top, w, h, color)
  local lowest, highest = 127, 0
  for _, note in ipairs(wave.notes) do
    lowest, highest = min(lowest, note[3]), max(highest, note[3])
  end
  local note_height = max(px(1), min(px(3), (h - px(6)) // (highest - lowest + 1)))
  local room = h - px(6) - note_height
  -- a single pitch stands in the middle
  local shift = highest == lowest and 0.5 * room or 0
  local beats = max(1, wave.beats or 1)
  for _, note in ipairs(wave.notes) do
    local start, length, pitch = note[1], note[2], note[3]
    local x = floor(start / beats * w)
    local width = max(px(1), min(w - x, floor(length / beats * w) - 1))
    local y = floor(room * (highest - pitch) / max(1, highest - lowest) + shift)
    ui.rect(x, top + px(3) + y, width, note_height, color)
  end
end

local function draw_peaks(wave, top, w, h, color)
  local highs, lows = wave.hi, wave.lo
  local count, loudest = #highs, 0.02
  for i = 1, count do
    loudest = max(loudest, highs[i], -lows[i])
  end
  local middle, scale = h / 2, (h / 2 - px(2)) / loudest
  for x = 0, w - 1 do
    local high, low = 0, 0
    local first = floor(x * count / w) + 1
    for i = first, max(first, floor((x + 1) * count / w)) do
      high, low = max(high, highs[i] or 0), min(low, lows[i] or 0)
    end
    local y1, y2 = floor(middle - high * scale + 0.5), floor(middle - low * scale + 0.5)
    if y2 <= y1 then
      y1, y2 = floor(middle), floor(middle) + 1
    end
    ui.rect(x, top + y1, 1, y2 - y1, color)
  end
end

local drawn_wave -- what the picture shows

-- Draws the sound into its picture: bright in the upper half, dimmed in the lower one. Returns
-- false while the sound is still being read.
local function draw_wave_picture(loop, w, h)
  local wave = Loops.wave(loop)
  if not wave then
    return false
  end
  local id = loop.path .. "|" .. w .. "|" .. h
  if drawn_wave == id then
    return true
  end
  drawn_wave = id
  local old_dest = gfx.dest
  gfx.dest = WAVE_PICTURE
  gfx.setimgdim(WAVE_PICTURE, -1, -1)
  gfx.setimgdim(WAVE_PICTURE, w, 2 * h)
  local color = loop.midi and "lo_midi" or "lo_audio"
  local draw = wave.notes and draw_notes or draw_peaks
  for half, line_color in ipairs({ colors[color .. "_lit"], colors[color .. "_dim"] }) do
    local top = (half - 1) * h
    ui.rect(0, top, w, h, colors[color])
    draw(wave, top, w, h, line_color)
  end
  gfx.dest = old_dest
  return true
end

-- where the picture stands in the panel: {x, y, width, height, loop}
local wave_box
-- where the line stands, in pixels from the left end of the picture
local line_x = -1

-- Played is bright, the rest dimmed, with a line between them.
local function draw_wave()
  local x, y, w, h, loop = table.unpack(wave_box)
  local is_playing = Loops.playing() == loop
  ui.rect(x, y, w, h, colors.b_foot)
  ui.box(x, y, w, h, px(5), colors[loop.midi and "lo_midi" or "lo_audio"])
  if not draw_wave_picture(loop, w, h) then
    return
  end
  -- the round corners stay free
  local inset, inset_y = px(2), px(1)
  local height = h - 2 * inset_y
  local played = is_playing and floor(Loops.position() * w) or w
  local function blit(from, to, picture_y)
    gfx.blit(
      WAVE_PICTURE,
      1,
      0,
      from,
      picture_y,
      to - from,
      height,
      x + from,
      y + inset_y,
      to - from,
      height
    )
  end
  gfx.a, gfx.mode = 1, 0
  if played > inset then
    blit(inset, min(played, w - inset), inset_y)
  end
  if played < w - inset then
    blit(max(inset, played), w - inset, h + inset_y)
  end
  if is_playing then
    line_x = played
    local line_width = max(1, px(1))
    local shown_x = max(inset, min(played, w - inset - px(1)))
    ui.rect(x + shown_x, y, line_width, h, colors.lo_line)
  end
end

-- The line goes on: only the picture is painted anew into the page, not the whole panel, unless
-- something lies over it.
function Library.move_player_line()
  if wave_box and floor(Loops.position() * wave_box[3]) == line_x then
    return
  end
  local is_same_loop = wave_box and wave_box[5] == Loops.playing()
  if not is_same_loop or ui.pop or ui.said() or ui.dirty then
    ui.dirty = true
    return
  end
  gfx.dest = PAGE_PICTURE
  draw_wave()
  gfx.dest, gfx.a, gfx.mode = SCREEN, 1, 0
  gfx.blit(PAGE_PICTURE, 1, 0, 0, 0, ui.w, ui.h, 0, 0, ui.w, ui.h)
end

-- ---------------- The player ----------------

-- "plays at 120", when the project has another tempo than the loop.
local function other_tempo_text(loop)
  local follows = Loops.opt.tempo and loop.loop and loop.tempo and not loop.midi
  if follows and abs(loop.tempo - Library.project_tempo()) >= 0.05 then
    return ("plays at %g"):format(Library.project_tempo())
  end
end

local function draw_facts(loop, x, y, w)
  local h, right = px(15), x + w
  local facts = Library.loop_facts(loop)
  for i, text in ipairs(facts) do
    if i > 1 then
      local dot_x = x + px(4)
      x = dot_x + ui.bold("·", dot_x, y, w, h, 10, colors.title) + px(4)
    end
    local is_key = i == #facts and loop.key
    if is_key then
      ui.icon("lo_chord", x, y, px(4), h, 0.85)
      x = x + px(5)
    end
    x = x + ui.bold(text, x, y, right - x, h, 10, colors.title)
  end
  local note = other_tempo_text(loop)
  if note and right - x > ui.width(note, 9) + px(10) then
    ui.text(note, x, y, right - x, h, 9, colors.b_small, "r")
  end
end

function Library.draw_player(x0, y)
  local h, w = px(Library.STRIP_HEIGHT), ui.w - x0
  ui.rect(x0, y, w, h, colors.b_foot)
  if not DARK then
    ui.rect(x0, y, w, 1, colors.b_line)
  end
  local loop, playing = loop_in_player(), Loops.playing()
  local wave_y, wave_height = y + px(6), px(19)
  local hit = Library.button("preview", x0 + px(8), y + px(6), px(BUTTON_WIDTH), {
    icon = playing and "lo_stop" or "lo_play",
    tip = playing and "Stop" or "Play. The loop is not in the project yet",
    is_off = not loop,
  })
  if hit.press then
    mouse.held = nil
    if playing then
      Library.stop_playing()
    else
      Library.play(loop)
    end
  end
  local x = x0 + px(8 + BUTTON_WIDTH + 7)
  local wave_width = x0 + w - px(8) - x
  wave_box = nil
  if not loop then
    ui.box(x, wave_y, wave_width, wave_height, px(5), colors.b_dead)
    local text_width = wave_width - px(12)
    local text = "Choose a loop to listen to it"
    ui.text(text, x + px(6), wave_y, text_width, wave_height, 10, colors.b_small, "c")
    return
  end
  local wave_hit = ui.hit("wave", x, wave_y, wave_width, wave_height, "Click: play from here")
  if wave_hit.press then
    mouse.held = nil
    Library.play(loop, max(0, min(0.999, (mouse.x - x) / wave_width)))
  end
  wave_box = { x, wave_y, wave_width, wave_height, loop }
  draw_wave()
  draw_facts(loop, x, y + px(27), wave_width)
end

-- ---------------- Volume ----------------

local function set_loudness(loudness)
  state.loudness = max(0, min(1, loudness))
  Loops.set_volume(state.loudness * state.loudness)
  ui.dirty = true
end

local function save_loudness()
  Library.setting("loops_volume", ("%.3f"):format(state.loudness))
end

local function draw_volume_slider(x, y, w, h)
  local knob_width, knob_height, groove_height = px(16), px(12), px(4)
  local room = w - knob_width
  local tip = "Preview Volume: off"
  if state.loudness > 0 then
    local decibels = 20 * math.log(state.loudness * state.loudness, 10)
    tip = ("Preview Volume: %.1f dB"):format(decibels)
  end
  local hit = ui.hit("volume", x, y, w, h, tip)
  if hit.held then
    set_loudness((mouse.x - x - knob_width / 2) / room)
  end
  if hit.wheel then
    set_loudness(state.loudness + (hit.wheel > 0 and VOLUME_STEP or -VOLUME_STEP))
    save_loudness()
    mouse.wheel = 0
  end
  if hit.release then
    save_loudness()
  end
  local groove_y = y + (h - groove_height) // 2
  local knob_x = x + floor(room * state.loudness + 0.5)
  local filled = knob_x - x + knob_width // 2
  ui.box(x, groove_y, w, groove_height, px(2), colors.lo_groove)
  ui.box(x, groove_y, filled, groove_height, px(2), colors.lo_slider)
  local knob_color = hit.held and { 255, 255, 255 } or { 238, 238, 238 }
  ui.box(knob_x, y + (h - knob_height) // 2, knob_width, knob_height, px(6), knob_color)
end

-- dark13: a button that opens the slider in a small window.
function Library.draw_volume_button(x, y)
  local hit = Library.button("loudness", x, y, px(BUTTON_WIDTH), {
    icon = "lo_loud",
    tip = "Preview Volume",
    is_lit = ui.pop and ui.pop.volume,
  })
  if not hit.press then
    return
  end
  mouse.held = nil
  -- this click has just closed the window
  if ui.closed then
    return
  end
  local w, h = min(px(208), ui.w - px(8)), px(54)
  local window_x, window_y = x + px(BUTTON_WIDTH) // 2 - w // 2, y - h - px(5)
  ui.keep = true
  ui.popup(window_x, window_y, w, h, function(left, top, width)
    ui.box(left, top, width, h, px(7), colors.b_card)
    local text_width = width - px(40)
    ui.bold("Preview Volume", left + px(24), top + px(9), text_width, px(17), 11, colors.title)
    ui.icon("lo_quiet", left + px(9), top + px(30), px(9), px(14), 0.6)
    ui.icon("lo_loud", left + width - px(24), top + px(30), px(16), px(14), 0.6)
    draw_volume_slider(left + px(22), top + px(28), width - px(50), px(18))
  end)
  ui.pop.volume = true
end

-- classic: options, how many loops, volume
function Library.draw_loops_footer(y)
  local top, height = y + px(8), px(BUTTON_HEIGHT)
  Library.draw_options_button(top)
  local slider_width = min(px(90), max(px(50), ui.w - px(200)))
  local slider_x = ui.w - px(24) - slider_width
  ui.icon("lo_quiet", slider_x - px(12), top, px(9), height, 0.7)
  ui.icon("lo_loud", slider_x + slider_width + px(3), top, px(16), height, 0.7)
  draw_volume_slider(slider_x, top, slider_width, height)

  local files_searched = Loops.version == 0 and Loops.scanning()
  local text
  if files_searched then
    text = Library.count_text(files_searched) .. " files"
  else
    local count = #state.items
    text = Library.count_text(count) .. (count == 1 and " item" or " items")
  end
  ui.text(text, px(49), top, slider_x - px(14 + 49), height, 11, colors.b_path, "c")
end

-- ---------------- No loops yet ----------------

-- A title or nil, and a text.
local function no_loops_text()
  if Loops.version == 0 then
    return nil, "Looking for loops …"
  elseif state.loop_type ~= "" and #Loops.list > 0 then
    if state.loop_type == "loops" then
      return nil, "No loops here, only one-shots."
    end
    return nil, "No one-shots here, only loops."
  end
  return "No loops yet",
    "Put your loops into the folder Loops in your home folder, or add the folder where they are."
end

function Library.draw_no_loops(x0, y, w, bottom)
  local LINE_HEIGHT = 16
  local x, width = x0 + px(20), w - px(40)
  local line_y = y + px(18)
  local function draw_lines(text, draw_text, color)
    for _, line in ipairs(ui.wrap(text, 11, width, 6)) do
      if line_y + px(LINE_HEIGHT) < bottom then
        draw_text(line, x, line_y, width, px(LINE_HEIGHT), 11, color, "c")
      end
      line_y = line_y + px(LINE_HEIGHT)
    end
    line_y = line_y + px(4)
  end
  local title, text = no_loops_text()
  if title then
    draw_lines(title, ui.bold, colors.title)
  end
  draw_lines(text, ui.text, colors.b_hint)
  if title and line_y + px(30) < bottom then
    local button_width = ui.width("Add Location…", 11) + px(24)
    local button_x = x0 + (w - button_width) // 2
    local hit = Library.button("add_loops", button_x, line_y + px(6), button_width, {
      text = "Add Location…",
      tip = "A folder with loops on this computer",
    })
    if hit.click then
      Library.add_folder()
    end
  end
end
