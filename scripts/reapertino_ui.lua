-- Toolkit of the panels: a window, docked or of its own, drawn with REAPER's own gfx functions, so
-- that nothing has to be installed. All panels (reapertino_panel_*.lua) are built with it.
--
-- HOW TO BUILD A PANEL
--
-- A panel is a file reapertino_panel_<name>.lua. An action opens it with L.panel("<name>"), see
-- keymap/scripts.tsv. It gives one function that draws everything and answers the mouse in the same
-- pass:
--
--   local U = dofile(HERE .. "reapertino_ui.lua")
--   local C, px = U.c, U.px
--   U.em = true -- letters as large as in the theme
--
--   local function draw()
--     local track = reaper.GetSelectedTrack(0, 0)
--     if not track then
--       return
--     end
--     local x, y, w, h = px(8), px(8), U.w - px(16), px(20)
--     local button = U.hit("mute", x, y, w, h, "Mute the selected track")
--     U.box(x, y, w, h, px(4), button.over and C.hover or C.card)
--     U.text("Mute", x, y, w, h, 11, C.text, "c")
--     if button.click then
--       U.change("Mute track", function() -- one undo step
--         reaper.SetMediaTrackInfo_Value(track, "B_MUTE", 1)
--       end)
--     end
--   end
--
--   -- a text with everything the panel shows. When it changes, the panel is drawn again
--   local function signature()
--     return tostring(reaper.GetSelectedTrack(0, 0))
--   end
--
--   U.run({ name = "example", title = "Example", command = "EXAMPLE", w = 230, h = 900, dock = 1,
--     draw = draw, signature = signature })
--
-- The pass runs when the mouse or keyboard did something, when the signature changed or when
-- U.dirty = true was set, never just because time went by. It draws into a picture. Only the level
-- meters are painted on top of that picture at every step. So a panel at rest costs next to nothing.
--
-- WHAT IS WHERE
--
--   Sizes and pictures  U.px, U.set, U.rect, U.box, U.image, U.icon, U.tinted, U.size, U.art, U.track_ink
--   Text                U.text, U.bold, U.width, U.shorten, U.wrap
--   Mouse               U.hit, U.inside, U.clip, U.take_wheel, U.mouse, U.tip, U.over
--   Typing              U.type, U.typing, U.finish, U.edit, U.utf8, U.KEY
--   Menus, windows      U.menu, U.popup, U.pop
--   Messages            U.say, U.said, U.note_hit, U.note_draw
--   Undo                U.change
--   Meters              U.meter, U.reduction, U.level   (reapertino_ui_meters.lua)
--   Keys for REAPER     U.to_reaper, U.own_key          (reapertino_ui_shortcuts.lua)
--   The window          U.run, U.close, U.away, U.middle
--   The keyboard focus  U.keep, U.focused, U.covered, U.focus, U.front, U.show, U.grab
--                                                       (reapertino_ui_focus.lua)
--
-- CONVENTIONS
--
--   x, y, w, h  a box in real pixels. Sizes in the code are pixels at 100%, U.px() makes real ones of them
--   c           a colour {red, green, blue}, 0 to 255. U.c has those of the look: C.text, C.card ...
--   alpha       how strong something is painted, 0 to 1, 1 when left out
--   id          any text that names a widget. It must be the same one in every pass
--
-- To change colours or pictures: panels/build.py makes them, one set per look, into dist/panels.
-- Every change of the project is one undo step with a name. The keyboard belongs to REAPER: after a
-- click it goes back to where it was, except while a text is typed or U.keep is set.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local floor, max, min = math.floor, math.max, math.min

-- ---------------- Settings ----------------

local DOUBLE_CLICK = 0.4 -- seconds between two clicks
local DOUBLE_CLICK_NEAR = 6 -- pixels between them
local DRAG_FROM = 4 -- pixels: a press that moved less is still a click
local TIP_AFTER = 0.7 -- seconds of rest until a help text is shown
local TIP_MOVE = 3 -- a move of more pixels takes it away
local MESSAGE_STAYS = 12 -- seconds
local MESSAGE_LINES = 6 -- at most
local SIGNATURE_EVERY = 0.06 -- seconds: how often a panel is asked whether its values changed
local SWALLOW_KEYS = 1.5 -- seconds, see swallow_since
local MOST_TEXTS = 4000 -- measured texts that are remembered
local MOST_FAULTS = 5 -- a panel that fails more often in a row ends

-- font size (pixels at 100%) -> its number for gfx.setfont
local FONT = { [7] = 8, [8] = 7, [9] = 1, [10] = 2, [11] = 3, [12] = 4, [13] = 5, [14] = 6 }

-- gfx pictures: the sheet with all pictures of the look, the page we draw on
local SHEET, PAGE = 1, 2

-- ---------------- The table of the toolkit ----------------

local U = {
  look = dofile(HERE .. "panels/look.lua"), -- colours and places of the pictures
  k = 1, -- scale: 1, 1.5 or 2
  sheet = nil, -- the same in percent, which picks the sheet of pictures
  w = 0, -- size of the window
  h = 0,
  em = nil, -- true: sizes of letters as in the theme and in Logic, see U.text
  dirty = nil, -- set it to true to have the panel drawn again
  edit = nil, -- the text that is typed now, see U.type
  pop = nil, -- the small window inside the panel, see U.popup
  over = nil, -- a function that paints something carried by the mouse, on top of the finished page
  keep = nil, -- true: the panel keeps the keyboard after a click, for a list with arrow keys
  focused = nil, -- the panel has the keyboard
  covered = nil, -- another tab of the docker covers the panel
  ending = nil, -- set by U.close
}
U.c = U.look.colour
local C = U.c

local Shortcuts = dofile(HERE .. "reapertino_ui_shortcuts.lua")
local Focus = dofile(HERE .. "reapertino_ui_focus.lua")

-- ---------------- Sizes, boxes and pictures ----------------

-- a size at 100% -> real pixels
function U.px(size)
  return floor(size * U.k + 0.5)
end
local px = U.px

-- the colour for the gfx functions that follow
function U.set(c, alpha)
  gfx.set(c[1] / 255, c[2] / 255, c[3] / 255, alpha or 1)
end
local set = U.set

-- a filled box
function U.rect(x, y, w, h, c, alpha)
  if w > 0 and h > 0 then
    set(c, alpha)
    gfx.rect(x, y, w, h, 1)
  end
end

-- the pixels of a round corner at the top left as {x, y, how much of it is covered}, counted once
-- per radius
local corners = {}
local function corner_pixels(radius)
  local pixels = corners[radius]
  if pixels then
    return pixels
  end
  pixels = {}
  for y = 0, radius - 1 do
    for x = 0, radius - 1 do
      -- each pixel is tried at 8 x 8 points
      local covered = 0
      for i = 0, 7 do
        for j = 0, 7 do
          local dx, dy = radius - (x + (i + 0.5) / 8), radius - (y + (j + 0.5) / 8)
          if dx * dx + dy * dy <= radius * radius then
            covered = covered + 1
          end
        end
      end
      if covered > 0 then
        pixels[#pixels + 1] = { x, y, covered / 64 }
      end
    end
  end
  corners[radius] = pixels
  return pixels
end

-- a filled box with round corners. which corners are round: nil all, "top", "bottom", "left", "right"
function U.box(x, y, w, h, radius, c, alpha, which)
  radius = min(radius, w // 2, h // 2)
  alpha = alpha or 1
  if radius < 1 then
    return U.rect(x, y, w, h, c, alpha)
  end
  local top_left = which ~= "bottom" and which ~= "right"
  local top_right = which ~= "bottom" and which ~= "left"
  local bottom_left = which ~= "top" and which ~= "right"
  local bottom_right = which ~= "top" and which ~= "left"
  -- the box without its corners
  set(c, alpha)
  gfx.rect(x + radius, y, w - 2 * radius, h, 1)
  gfx.rect(x, y + radius, radius, h - 2 * radius, 1)
  gfx.rect(x + w - radius, y + radius, radius, h - 2 * radius, 1)
  -- the square ones
  if not top_left then
    gfx.rect(x, y, radius, radius, 1)
  end
  if not top_right then
    gfx.rect(x + w - radius, y, radius, radius, 1)
  end
  if not bottom_left then
    gfx.rect(x, y + h - radius, radius, radius, 1)
  end
  if not bottom_right then
    gfx.rect(x + w - radius, y + h - radius, radius, radius, 1)
  end
  -- the round ones
  for _, pixel in ipairs(corner_pixels(radius)) do
    local dx, dy = pixel[1], pixel[2]
    gfx.a = alpha * pixel[3]
    if top_left then
      gfx.rect(x + dx, y + dy, 1, 1, 1)
    end
    if top_right then
      gfx.rect(x + w - 1 - dx, y + dy, 1, 1, 1)
    end
    if bottom_left then
      gfx.rect(x + dx, y + h - 1 - dy, 1, 1, 1)
    end
    if bottom_right then
      gfx.rect(x + w - 1 - dx, y + h - 1 - dy, 1, 1, 1)
    end
  end
end

-- where a picture is on the sheet: {x, y, width, height, number of frames, frames in a row}. nil: there is none
function U.art(name)
  return U.look.art[U.sheet][name]
end

-- width and height of a picture
function U.size(name)
  local art = U.art(name)
  return art[3], art[4]
end

-- a picture. frame: of a picture with several, for example a knob, from 0. The pictures are white, or
-- have their own colours
function U.image(name, x, y, alpha, frame)
  local art = U.art(name)
  if not art then
    return
  end
  local sheet_x, sheet_y, w, h, frames, per_row = table.unpack(art)
  frame = max(0, min(frames - 1, frame or 0))
  gfx.a, gfx.mode = alpha or 1, 0
  local from_x, from_y = sheet_x + frame % per_row * w, sheet_y + frame // per_row * h
  gfx.blit(SHEET, 1, 0, from_x, from_y, w, h, floor(x), floor(y), w, h)
end

-- a picture in the middle of a box
function U.icon(name, x, y, w, h, alpha)
  local art = U.art(name)
  if art then
    U.image(name, x + (w - art[3]) // 2, y + (h - art[4]) // 2, alpha)
  end
end

-- a white picture in a colour, on a background of one flat colour
function U.tinted(name, x, y, c, background)
  local art = U.art(name)
  if not art then
    return
  end
  U.image(name, x, y)
  -- white becomes c, and the background stays what it is
  local factor, offset = {}, {}
  for i = 1, 3 do
    factor[i] = (c[i] - background[i]) / (255 - background[i])
    offset[i] = (background[i] + 0.5) / 255 * (1 - factor[i])
  end
  gfx.a = 1
  gfx.muladdrect(
    floor(x),
    floor(y),
    art[3],
    art[4],
    factor[1],
    factor[2],
    factor[3],
    1,
    offset[1],
    offset[2],
    offset[3],
    0
  )
end

-- the colour of a track icon for a track colour, the same rule as in the track list (tile_color in
-- theme/parts/symbols.py): a dark track colour is made stronger, only then white is mixed in
local ICON_BRIGHTNESS = 148 -- at least
function U.track_ink(c)
  local brightness = 0.299 * c[1] + 0.587 * c[2] + 0.114 * c[3] + 0.01
  local strongest = max(c[1], c[2], c[3]) + 0.01
  local gain = max(1, min(ICON_BRIGHTNESS / brightness, 255 / strongest, 4))
  brightness = brightness * gain
  local white = 0
  if brightness < ICON_BRIGHTNESS then
    white = (ICON_BRIGHTNESS - brightness) / (255 - brightness)
  end
  local ink = {}
  for i = 1, 3 do
    ink[i] = min(255, c[i] * gain * (1 - white) + 255 * white)
  end
  return ink
end

-- ---------------- Text ----------------
-- size: 7 to 14. With U.em = true sizes are as in the theme and in Logic, letters of 11 pixels are
-- as large as in the mixer. Without it a size is the height of the whole line, about a fifth smaller.

-- widths and shortened texts that were measured already
local widths, shortened, remembered = {}, {}, 0

local function font(size)
  gfx.setfont(FONT[size])
end

-- The font of all panels. REAPER brings Inter 4 along. On Windows an "Inter Medium" that is installed
-- in the system goes before it, and in the panels the letters of version 3 are broken there: a t
-- looks like a wave. Its letters have other widths, so four signs, compared with the figure 0, tell
-- which one it is: 0.86 in version 4, 0.74 in version 3, 0.89 and more in the fonts that Windows
-- takes when there is no Inter. Measured in a large size, in a small one the widths are rounded to
-- the same
local INTER_4_RATIO, RATIO_TOLERANCE = 0.858, 0.015
local MEASURING_FONT, MEASURING_SIZE = 16, -400
local face
function U.face()
  if face then
    return face
  end
  face = "Inter Medium"
  local system = os.getenv("REAPERTINO_OS") or r.GetOS()
  if system:lower():find("^win") then
    gfx.setfont(MEASURING_FONT, face, MEASURING_SIZE)
    local signs, zeros = gfx.measurestr("%\"1'"), gfx.measurestr("0000")
    if zeros <= 0 or math.abs(signs / zeros - INTER_4_RATIO) > RATIO_TOLERANCE then
      face = "Segoe UI" -- every Windows has it
    end
  end
  return face
end

local function forget_texts()
  widths, shortened, remembered = {}, {}, 0
end

local function remember_text()
  if remembered > MOST_TEXTS then
    forget_texts()
  end
  remembered = remembered + 1
end

-- how wide a text is
function U.width(s, size)
  local key = size .. s
  local width = widths[key]
  if not width then
    font(size)
    width = gfx.measurestr(s)
    remember_text()
    widths[key] = width
  end
  return width
end

-- a text that fits into the width w: "Plucked Nylon G…"
function U.shorten(s, size, w)
  if U.width(s, size) <= w then
    return s
  end
  -- a name out of an old MIDI file, utf8.codes stops at it
  if not utf8.len(s) then
    s = s:gsub("[\x80-\xFF]", "?")
  end
  local key = size .. "/" .. w .. "/" .. s
  if shortened[key] then
    return shortened[key]
  end
  local starts = {} -- where each character begins
  for position in utf8.codes(s, true) do
    starts[#starts + 1] = position
  end
  local function first_characters(count)
    return s:sub(1, starts[count + 1] - 1):gsub("%s+$", "") .. "…"
  end
  -- the most characters that fit are between fits and most
  local fits, most = 0, #starts - 1
  while fits < most do
    local middle = (fits + most + 1) // 2
    if U.width(first_characters(middle), size) <= w then
      fits = middle
    else
      most = middle - 1
    end
  end
  local result = ""
  if fits > 0 then
    result = first_characters(fits)
  end
  remember_text()
  shortened[key] = result
  return result
end

-- one line of text in the middle of a box's height, shortened when it does not fit. how: nil left,
-- "c" centred, "r" right. Returns its width
function U.text(s, x, y, w, h, size, c, how, alpha)
  s = tostring(s):gsub("[\r\n]", " ")
  s = U.shorten(s, size, w)
  if s == "" then
    return 0
  end
  local tw = U.width(s, size)
  font(size)
  set(c, alpha)
  if how == "c" then
    gfx.x = x + (w - tw) // 2
  elseif how == "r" then
    gfx.x = x + w - tw
  else
    gfx.x = x
  end
  gfx.y = y + (h - gfx.texth) // 2
  gfx.drawstr(s)
  return tw
end

-- the same in bold. There is no bold font: the letters get half a pixel more
function U.bold(s, x, y, w, h, size, c, how)
  U.text(s, x, y, w, h, size, c, how)
  return U.text(s, x + 1, y, w, h, size, c, how, 0.5)
end

-- a text broken into lines of the width w, at most so many
function U.wrap(text, size, w, most)
  local lines, line = {}, ""
  for word in text:gmatch("%S+") do
    local longer = word
    if line ~= "" then
      longer = line .. " " .. word
    end
    if line ~= "" and U.width(longer, size) > w then
      lines[#lines + 1] = line
      line = word
    else
      line = longer
    end
  end
  lines[#lines + 1] = line
  if #lines > most then
    lines[most] = lines[most] .. " …"
    for i = #lines, most + 1, -1 do
      lines[i] = nil
    end
  end
  return lines
end

-- ---------------- Mouse ----------------

-- U.mouse, what the mouse does in this step. A panel may use:
--   x, y                    where it is in the window
--   over                    the id of the widget under the mouse
--   held                    the id that was pressed and is not released yet
--   sx, sy, moved           where that press was, and whether it has become a drag
--   down, rdown             left and right button are down
--   pressed, released       the left button went down or up in this step
--   right                   the right button went down in this step
--   taken                   a widget has answered this press. Set it to true to keep it from the others
--   ctrl, shift, alt, cap   modifiers, cap is gfx.mouse_cap
--   wheel, hwheel           the wheel was turned
--   now, gap                time of this step, and since the one before
--   on                      the mouse is inside the window
local M = { x = -1, y = -1, wheel = 0, hwheel = 0 }
U.mouse = M

-- the part of the window that answers, {x, y, w, h}, for a list that is scrolled
local clip
-- limits all widgets that follow to a box, U.clip() ends that
function U.clip(x, y, w, h)
  clip = x and { x, y, w, h } or nil
end

local function mouse_within(x, y, w, h)
  return M.y >= y and M.y < y + h and M.x >= x and M.x < x + w
end

-- is the mouse in this box, and is nothing lying over it?
function U.inside(x, y, w, h)
  if not mouse_within(x, y, w, h) then
    return false
  end
  local pop = U.pop
  if pop and not pop.drawing and pop.x and mouse_within(pop.x, pop.y, pop.w, pop.h) then
    return false
  end
  return not clip or mouse_within(clip[1], clip[2], clip[3], clip[4])
end

local function press(id, answer)
  answer.press = true
  -- M.gap: on a busy machine a press may be as old as the step before
  answer.double = M.last_id == id
    and M.now - (M.last_time or 0) - min(DOUBLE_CLICK, M.gap) < DOUBLE_CLICK
    and math.abs(M.x - M.last_x) + math.abs(M.y - M.last_y) < px(DOUBLE_CLICK_NEAR)
  M.held, M.taken = id, true
  M.sx, M.sy, M.moved = M.x, M.y, false
  -- after a double-click the next one is a first click again, and an Alt-click is complete in itself
  if answer.double or M.alt then
    M.last_id = ""
  else
    M.last_id = id
  end
  M.last_time, M.last_x, M.last_y = M.now, M.x, M.y
end

local function hold(answer)
  answer.held, answer.dx, answer.dy = true, M.x - M.sx, M.y - M.sy
  if math.abs(answer.dx) + math.abs(answer.dy) >= px(DRAG_FROM) then
    M.moved = true
    M.last_id = "" -- two short drags are no double-click
  end
  answer.moved = M.moved
  if M.released then
    answer.release = true
    answer.click = answer.over and not M.moved
    M.done = true
  end
end

local NONE = {}
-- What the mouse does with one box, a table with these fields, nil when not:
--   over           the mouse is on it
--   press          the button went down on it in this step
--   double         and that was the second click of a double-click
--   held, dx, dy   it was pressed and is not released yet, and how far the mouse has moved since
--   moved          that has become a drag
--   release        the button went up in this step, wherever that was
--   click          released on it without a drag
--   right          the right button went down on it
--   wheel          the wheel was turned over it
-- tip: help text
function U.hit(id, x, y, w, h, tip)
  local over = U.inside(x, y, w, h) and (not M.held or M.held == id)
  if not over and M.held ~= id then
    return NONE
  end
  local answer = { over = over }
  if over then
    M.over = id
    if tip then
      U.tip(id, tip)
    end
    if M.pressed and not M.taken then
      press(id, answer)
    end
    if M.right and not M.taken then
      answer.right, M.taken = true, true
    end
  end
  if M.held == id then
    hold(answer)
  end
  if over and M.wheel ~= 0 then
    answer.wheel = M.wheel
  end
  return answer
end

-- how far the wheel was turned (120 a notch); nobody else gets it then
function U.take_wheel()
  local wheel = M.wheel
  M.wheel = 0
  return wheel
end

-- ---------------- Help texts ----------------

-- the help text of the widget under the mouse: id, text, since (when the mouse came to rest), seen
-- (asked for in this pass), shown, x, y (where the mouse was then)
local tip = {}

-- REAPER needs up to half a second to take a text away, and as long as it lies there it catches
-- every click. One that gets another text first is out of the way at once
local function hide_tip()
  local x, y = r.GetMousePosition()
  r.TrackCtl_SetToolTip(" ", x + 14, y + 18, true)
  r.TrackCtl_SetToolTip("", x + 14, y + 18, true)
  tip.shown = nil
end

-- a help text after a moment of rest, as REAPER shows it. Mostly given to U.hit
function U.tip(id, text)
  if tip.id ~= id then
    if tip.shown then
      hide_tip()
    end
    tip = { id = id, text = text, since = M.now }
  else
    tip.text = text
  end
  tip.seen = true
end

local function show_tip(x, y)
  tip.x, tip.y, tip.shown = x, y, true
  -- at the lower edge of the screen REAPER would push it up, onto the mouse: there it stands above
  local _, line_breaks = tip.text:gsub("\n", "")
  local height = px(20 * (line_breaks + 1) + 8)
  local _, top, _, bottom = r.my_getViewport(0, 0, 0, 0, x, y, x + 1, y + 1, false)
  local tip_y = y + 18
  if top < bottom and tip_y + height > bottom then
    tip_y = y - height
  end
  r.TrackCtl_SetToolTip(tip.text, x + 14, tip_y, true)
end

-- drawn: the page was painted in this step. Only then it is known whether the mouse still is where
-- the text belongs
local function step_tip(drawn)
  if drawn then
    if not tip.seen then
      if tip.shown then
        hide_tip()
      end
      tip = {}
    end
    tip.seen = nil
  end
  if not tip.id then
    return
  end
  if M.held or U.edit or U.pop then
    if tip.shown then
      hide_tip()
    end
    tip.since = M.now
    return
  end
  -- it may lie over what the mouse is going to
  local x, y = r.GetMousePosition()
  if tip.shown and math.abs(x - tip.x) + math.abs(y - tip.y) > TIP_MOVE then
    hide_tip()
    tip.since = M.now
  end
  if not tip.shown and M.now - tip.since > TIP_AFTER then
    show_tip(x, y)
  end
end

-- ---------------- Typing ----------------
-- U.type() starts it, U.typing() draws the line in every pass. The keys go there until Enter, Escape
-- or a click beside the line.

-- keys as a panel gets them. Other keys are their character: 97 is "a"
local KEY = Shortcuts.KEY
U.KEY = {
  left = KEY.left,
  right = KEY.right,
  up = KEY.up,
  down = KEY.down,
  enter = KEY.enter,
  escape = KEY.escape,
  pageup = KEY.pageup,
  pagedown = KEY.pagedown,
  delete = KEY.delete,
}
local CTRL_A = 1

-- The line went away while somebody typed: what still comes, up to a pause, a click, Enter or
-- Escape, is no command for REAPER. The time of the last such key
local swallow_since

-- a text that is not UTF-8 (a lyric or a name out of an old MIDI file) as such: its odd bytes are read as Latin-1
function U.utf8(s)
  if utf8.len(s) then
    return s
  end
  local parts, i = {}, 1
  while i <= #s do
    local ok, bad = utf8.len(s, i)
    if ok then
      parts[#parts + 1] = s:sub(i)
      break
    end
    parts[#parts + 1] = s:sub(i, bad - 1) .. utf8.char(s:byte(bad))
    i = bad + 1
  end
  return table.concat(parts)
end

-- Lets the user type into the line id, beginning with a text that is marked. done(text) is called at
-- the end, live(text) at every change. This makes U.edit, which has these fields:
--   id, text
--   at            the cursor, in bytes
--   all           everything is marked
--   done, live    see above
--   stop          a panel may set it: called when the typing ends without a result
--   keys          a panel may set it: keys(key) gets every key first, true when it has used it, for
--                 example for the arrows of a list
--   fresh, seen   for this file: just begun, drawn in this pass
--   awake         for this file: the window has had the keyboard since
--   x, y, w, h    where it was drawn
function U.type(id, text, done, live)
  text = U.utf8(text)
  swallow_since = nil
  U.edit =
    { id = id, text = text, at = #text, all = #text > 0, done = done, live = live, fresh = true }
  U.dirty = true
  gfx.setcursor(0)
end

-- ends the typing. ok = true: the text counts
function U.finish(ok)
  local edit = U.edit
  if not edit then
    return
  end
  U.edit = nil
  U.dirty = true
  if ok and edit.done then
    edit.done(edit.text)
  elseif not ok and edit.stop then
    edit.stop()
  end
end

-- the character of a key, nil when it is none. Characters above 255 come as "u" and the number
local function character_of(key)
  local code
  if key < 256 then
    code = key
  elseif key >> 24 == string.byte("u") then
    code = key & 0xFFFFFF
  end
  if code and code >= 32 and code ~= 127 and code < 0x110000 then
    return utf8.char(code)
  end
end

-- the text gets a new part before and after the cursor
local function put(edit, before, after)
  edit.text, edit.at, edit.all = before .. after, #before, false
  if edit.live then
    edit.live(edit.text)
  end
end

local function delete_key(edit, key, before, after)
  if edit.all then
    put(edit, "", "")
  elseif key == KEY.backspace and before ~= "" then
    local last = utf8.offset(before, -1) or 1
    put(edit, before:sub(1, last - 1), after)
  elseif key == KEY.delete and after ~= "" then
    local second = utf8.offset(after, 2) or #after + 1
    put(edit, before, after:sub(second))
  end
end

local function cursor_key(edit, key, before, after)
  if key == KEY.home then
    edit.at = 0
  elseif key == KEY["end"] then
    edit.at = #edit.text
  elseif key == KEY.left then
    if edit.all or before == "" then
      edit.at = 0
    else
      edit.at = utf8.offset(before, -1) - 1
    end
  elseif edit.all then
    edit.at = #edit.text
  elseif after ~= "" then
    edit.at = edit.at + (utf8.offset(after, 2) or #after + 1) - 1
  end
  edit.all = false
end

-- a key for the line that is typed in. false when there is none
local function typing_key(key)
  local edit = U.edit
  if not edit then
    return false
  end
  U.dirty = true
  if edit.keys and edit.keys(key) then
    return true
  end
  local before, after = edit.text:sub(1, edit.at), edit.text:sub(edit.at + 1)
  if key == KEY.enter then
    U.finish(true)
  elseif key == KEY.escape then
    U.finish(false)
  elseif key == KEY.backspace or key == KEY.delete then
    delete_key(edit, key, before, after)
  elseif key == KEY.left or key == KEY.right or key == KEY.home or key == KEY["end"] then
    cursor_key(edit, key, before, after)
  elseif key == CTRL_A then
    edit.all = #edit.text > 0
  else
    local character = character_of(key)
    if character and edit.all then
      put(edit, character, "")
    elseif character then
      put(edit, before .. character, after)
    end
  end
  return true
end

-- a text that is too long for its line: only the whole characters that fit. offset: where the text
-- begins, seen from x (left of it)
local function draw_scrolled(text, size, x, w, offset)
  local first, last = 1, #text
  for position in utf8.codes(text, true) do
    local left = U.width(text:sub(1, position - 1), size) + offset
    if left < 0 then
      first = nil
    elseif not first then
      first = position
      gfx.x = x + left
    end
    if left > w - px(8) then
      last = position - 1
      break
    end
  end
  gfx.drawstr(text:sub(first or 1, last))
end

-- the line itself: draws the text that is typed, with cursor. false, and nothing is drawn, when this
-- id is not being typed in: then the panel draws its text as always. how: as in U.text
function U.typing(id, x, y, w, h, size, c, how)
  local edit = U.edit
  if not edit or edit.id ~= id then
    return false
  end
  edit.seen = true
  edit.x, edit.y, edit.w, edit.h = x, y, w, h
  local text_width = U.width(edit.text, size)
  local cursor = U.width(edit.text:sub(1, edit.at), size)
  local too_long = text_width > w
  local offset = 0
  if too_long then -- scrolled so that the cursor can be seen
    offset = -max(0, min(text_width - w + px(2), cursor - w // 2))
  elseif how == "c" then
    offset = max(0, (w - text_width) // 2)
  elseif how == "r" then
    offset = max(0, w - text_width - px(1))
  end
  font(size)
  local line_height = gfx.texth
  local text_y = y + (h - line_height) // 2
  if edit.all then
    local left, right = max(x, x + offset), min(x + w, x + offset + text_width)
    U.rect(left, text_y, right - left, line_height, C.accent, 0.75)
  end
  set(c)
  gfx.x, gfx.y = x + offset, text_y
  if too_long then
    draw_scrolled(edit.text, size, x, w, offset)
  else
    gfx.drawstr(edit.text)
  end
  if not edit.all then
    U.rect(x + offset + cursor, text_y, max(1, px(1)), line_height, C.text)
  end
  return true
end

-- ---------------- Menus ----------------

-- the name of an entry for gfx.showmenu, where some signs have a meaning
local function menu_name(name)
  name = tostring(name):gsub("[|\r\n]", " "):gsub("&", "&&")
  -- An entry without text would count as a line and shift the numbers of all that follow. The sign
  -- in front has no width
  if name:match("^%s*[#!<>]") or not name:find("%S") then
    name = "\u{200B}" .. name
  end
  return name
end

-- the entries of a list as gfx.showmenu wants them. Their functions are added to actions
local function menu_entries(list, actions)
  local entries, line_before = {}, false
  for _, item in ipairs(list) do
    local is_empty_menu = item.sub and #item.sub == 0
    if item[1] == "-" then
      line_before = #entries > 0
    elseif not is_empty_menu then
      if line_before then
        entries[#entries] = entries[#entries] .. "|"
        line_before = false
      end
      local marks = (item.on and "!" or "") .. (item.off and "#" or "")
      if item.sub then
        local inner = menu_entries(item.sub, actions)
        entries[#entries + 1] = ">" .. marks .. menu_name(item[1])
        table.move(inner, 1, #inner, #entries + 1, entries)
        -- "<" in front of the last entry closes the menu. When that is itself the end of a menu
        -- inside, a "<" of its own does, which shows nothing and has no number
        if inner[#inner]:sub(1, 1) == "<" then
          entries[#entries + 1] = "<"
        else
          entries[#entries] = "<" .. entries[#entries]
        end
      else
        actions[#actions + 1] = item[2] or false
        entries[#entries + 1] = marks .. menu_name(item[1])
      end
    end
  end
  return entries
end

-- opens a menu at x, y of the window, or at the mouse, and runs what is picked. list: entries
-- {"Name", function, on = tick, off = grey, sub = list of a menu inside}, or {"-"} for a line. true
-- when something was picked
function U.menu(list, x, y)
  local actions = {}
  local s = table.concat(menu_entries(list, actions), "|")
  gfx.x, gfx.y = x or gfx.mouse_x, y or gfx.mouse_y
  local picked = floor(gfx.showmenu(s))
  M.held, M.down, U.dirty = nil, false, true -- the button went up inside the menu
  if picked > 0 and actions[picked] then
    actions[picked]()
  end
  return picked > 0
end

-- ---------------- A small window inside the panel ----------------

-- opens it over everything else, moved so that it fits. draw(x, y, w, h) draws it in every pass. A
-- click beside it closes it, or U.pop = nil
function U.popup(x, y, w, h, draw)
  U.pop = {
    x = max(px(4), min(x, U.w - w - px(4))),
    y = max(px(4), min(y, U.h - h - px(4))),
    w = w,
    h = h,
    draw = draw,
    fresh = true, -- the click that opened it does not close it
  }
  U.dirty = true
end

local function draw_popup()
  local pop = U.pop
  if not pop then
    return
  end
  if M.pressed and not pop.fresh and not mouse_within(pop.x, pop.y, pop.w, pop.h) then
    U.pop = nil
    U.dirty = true
    return
  end
  pop.fresh, pop.drawing = false, true
  clip = nil
  U.box(pop.x - 1, pop.y - 1, pop.w + 2, pop.h + 2, px(8), { 0, 0, 0 }, 0.6)
  U.box(pop.x, pop.y, pop.w, pop.h, px(7), C.card)
  pop.draw(pop.x, pop.y, pop.w, pop.h)
  pop.drawing = false
end

-- ---------------- Messages ----------------
-- One message at the lower edge of the panel. A panel calls U.note_hit(bottom) before everything that
-- the message may cover, so that it answers the mouse first, and U.note_draw() after it.

-- the one that is shown now: text, bad, till (time), and where it was drawn: x, y, w, h, lines
local message

-- shows a message for a while. bad: it tells of a fault. U.say() takes it away
function U.say(text, bad, seconds)
  if text then
    message = { text = text, bad = bad, till = r.time_precise() + (seconds or MESSAGE_STAYS) }
  else
    message = nil
  end
  U.dirty = true
end

-- is there a message?
function U.said()
  return message ~= nil
end

-- places the message above bottom. Returns its upper edge, or bottom when there is none
function U.note_hit(bottom)
  if not message then
    return bottom
  end
  local x, w = px(8), U.w - px(16)
  local lines = U.wrap(message.text, 11, w - px(36), MESSAGE_LINES)
  local h = #lines * px(15) + px(10)
  local y = bottom - h - px(6)
  message.x, message.y, message.w, message.h, message.lines = x, y, w, h, lines
  if U.hit("note", x, y, w, h, "Click to close").click then
    U.say()
  end
  return y - px(2)
end

function U.note_draw()
  if not message or not message.lines then
    return
  end
  local x, y, w, h = message.x, message.y, message.w, message.h
  U.box(x - 1, y - 1, w + 2, h + 2, px(7), { 0, 0, 0 }, 0.5)
  U.box(x, y, w, h, px(6), C.card)
  U.rect(x, y + px(6), px(2), h - px(12), message.bad and C.latch or C.accent)
  U.icon("i_info", x + px(5), y, px(18), h, 0.8)
  for i, line in ipairs(message.lines) do
    U.text(line, x + px(28), y + px(5) + (i - 1) * px(15), w - px(36), px(15), 11, C.text)
  end
end

-- ---------------- Undo ----------------

-- Changes the project with fn as one undo step, also when fn fails. fn returns false when nothing
-- changed: then there is no step. flags: what changed, as for Undo_EndBlock2, all when left out
function U.change(name, fn, flags)
  r.Undo_BeginBlock2(0)
  r.PreventUIRefresh(1)
  local ok, result = xpcall(fn, debug.traceback)
  r.PreventUIRefresh(-1)
  if ok and result == false then
    r.Undo_EndBlock2(0, "", 0)
  else
    r.Undo_EndBlock2(0, "ReaPertino: " .. name, flags or -1)
  end
  r.UpdateArrange()
  U.dirty = true
  if not ok then
    error(result, 0)
  end
end

-- ---------------- Meters ----------------

-- gives U the functions U.meter, U.reduction and U.level
local Meters = dofile(HERE .. "reapertino_ui_meters.lua")(U)

-- ---------------- Keys for REAPER ----------------

-- hands a key to REAPER as if it had been pressed in the main window. false when REAPER has nothing
-- on it, or without SWS
function U.to_reaper(key)
  return Shortcuts.send(key, M)
end

-- is the key the shortcut of this command ("NEW_TRACKS")? For a dialog, whose own key closes it. Only
-- shortcuts with Ctrl, Alt or Super and a letter
function U.own_key(key, command)
  return Shortcuts.opens(key, command)
end

-- ---------------- The window ----------------

-- ExtState: what is kept, and what only counts while REAPER runs
local SETTINGS, LIVE = "ReaPertino", "ReaPertinoLive"

-- what was given to U.run
local panel
local window = {
  open = true, -- false when it was closed, not ended by a second start
  behind = false, -- another tab of the docker covers it
  place = nil, -- where it is, as it is saved
  signature = nil, -- of the values that are shown
  signature_at = 0, -- when to ask for it again
  fitted = nil, -- a dialog: {w, h, scale} it was made for
  has_page = false, -- the picture we draw on was made
}

-- where a window of this size stands in the middle of REAPER's main window, inside the screen.
-- Without SWS: in the middle of the screen with the mouse
function U.middle(w, h)
  local ok, left, top, right, bottom
  if r.BR_Win32_GetWindowRect then
    ok, left, top, right, bottom = r.BR_Win32_GetWindowRect(r.GetMainHwnd())
  end
  if not ok then
    local x, y = r.GetMousePosition()
    left, top, right, bottom = r.my_getViewport(0, 0, 0, 0, x, y, x + 1, y + 1, true)
  end
  -- on macOS y grows upwards
  if top > bottom then
    top, bottom = bottom, top
  end
  local x, y = (left + right - w) // 2, (top + bottom - h) // 2
  local center_x, center_y = (left + right) // 2, (top + bottom) // 2
  local screen_left, screen_top, screen_right, screen_bottom =
    r.my_getViewport(0, 0, 0, 0, center_x, center_y, center_x + 1, center_y + 1, true)
  if screen_top > screen_bottom then
    screen_top, screen_bottom = screen_bottom, screen_top
  end
  return floor(max(screen_left, min(x, screen_right - w))),
    floor(max(screen_top, min(y, screen_bottom - h)))
end

-- ends a dialog
function U.close()
  U.ending = true
end

-- Closes a dialog for something that opens windows of REAPER, and calls fn then. When fn returns a
-- text, the dialog comes back with it as a message, else it ends
local away -- {fn, wait = rounds to wait, closed = true when the window is gone}
function U.away(fn)
  away = { fn = fn, wait = 2 }
end

-- brings the panel to the front and gives it the keyboard, for a key pressed elsewhere
function U.focus()
  Focus.take()
end

-- to the front when another tab covers it, the keyboard stays where it is
function U.front()
  if window.behind then
    Focus.raise_tab()
  end
end

-- the same, and a panel in a window of its own comes above the other windows
function U.show()
  if gfx.dock(-1) & 1 == 1 then
    U.front()
  else
    Focus.raise_window()
  end
end

-- takes the keyboard back from a window that opened by itself. A click into the main window counts
function U.grab()
  if not U.focused then
    Focus.take_back()
  end
end

-- ---------------- Starting: a second start closes the panel ----------------
-- REAPER ends the old copy itself and then starts the new one, which sees that and leaves. Two marks
-- with a time tell it so: "_end", written by a copy that is ended from outside, and "_key", written
-- when a key pressed in the panel goes to REAPER. If that was the panel's own key, REAPER starts the
-- new copy while the old one still runs, so there is no "_end" yet.

local function mark(which)
  return "panel_" .. panel.name .. which
end

-- the time in a mark, which is taken away
local function take_mark(which)
  local time = tonumber(r.GetExtState(LIVE, mark(which)))
  r.DeleteExtState(LIVE, mark(which), false)
  return time
end

-- was the panel open when its action was started again?
local function was_open()
  local ended, key_sent = take_mark("_end"), take_mark("_key")
  -- The old copy takes the mark back when the key was for something else, so a slow machine may
  -- take its time here
  if key_sent and r.time_precise() - key_sent < 10 then
    r.SetExtState(LIVE, mark("_key"), "closed", false)
    return true
  end
  -- The old copy ended right before this one started. Not the time of now: a slow machine needs
  -- more than a second to load the files
  return ended and (reapertino_started or r.time_precise()) - ended < 1
end

-- whether the panel is opened again with REAPER. A dialog never is
local function save_open(is_open)
  if not panel.dialog then
    r.SetExtState(SETTINGS, "panel_" .. panel.name, is_open and "1" or "0", true)
  end
end

-- the panel's button in the toolbars
local function set_button(is_on)
  local id = r.NamedCommandLookup("_RSREAPERTINO_" .. panel.command)
  if id ~= 0 then
    r.SetToggleCommandState(0, id, is_on and 1 or 0)
    r.RefreshToolbar2(0, id)
  end
end

-- ---------------- Opening, size and scale ----------------

-- 100, 150 or 200%, the steps of the theme
local function update_scale()
  local scale = 1
  if gfx.ext_retina >= 1.74 then
    scale = 2
  elseif gfx.ext_retina >= 1.34 then
    scale = 1.5
  end
  if U.sheet and scale == U.k then
    return
  end
  U.k, U.sheet = scale, floor(scale * 100)
  forget_texts()
  gfx.loadimg(SHEET, HERE .. "panels/sheet-" .. U.sheet .. ".png")
  -- a negative size is that of the letters, a positive one that of the line
  local sign = U.em and -1 or 1
  for size, number in pairs(FONT) do
    gfx.setfont(number, U.face(), sign * floor(size * scale + 0.5))
  end
end

-- a dialog has a size of its own, and stands in the middle again when the scale has changed
local function fit_dialog()
  local w, h = panel.size()
  local fitted = window.fitted
  if fitted and fitted.w == w and fitted.h == h and fitted.scale == U.k then
    return
  end
  if not fitted and U.k == 1 then -- as gfx.init has made it
  elseif fitted and fitted.scale == U.k then
    gfx.init("", px(w), px(h))
  else
    gfx.init("", px(w), px(h), 0, U.middle(px(w), px(h)))
  end
  window.fitted = { w = w, h = h, scale = U.k }
  U.dirty = true
end

local function open_dialog()
  local w, h = panel.size()
  local x, y = U.middle(w, h)
  gfx.init(panel.title, w > 80 and w or panel.w, h > 80 and h or panel.h, 0, x, y)
  -- before the window is painted for the first time
  update_scale()
  fit_dialog()
end

-- where it was the last time, else in its docker
local function open_panel()
  local dock, w, h, x, y = r.GetExtState(SETTINGS, "place_" .. panel.name)
    :match("^(%-?%d+) (%d+) (%d+) (%-?%d+) (%-?%d+)$")
  if dock then
    dock, w, h, x, y = tonumber(dock), tonumber(w), tonumber(h), tonumber(x), tonumber(y)
    w = w > 80 and w or nil
    h = h > 80 and h or nil
  elseif panel.float then
    dock = 0
    x, y = U.middle(panel.w, panel.h)
  else
    dock = panel.dock << 8 | 1 -- 1: docked
  end
  gfx.init(panel.title, w or panel.w, h or panel.h, dock, x or 200, y or 120)
end

local function at_exit()
  local closed_by_key = r.GetExtState(LIVE, mark("_key")) == "closed"
  r.DeleteExtState(LIVE, mark("_key"), false)
  if window.open and not closed_by_key and not window.behind then
    r.SetExtState(LIVE, mark("_end"), tostring(r.time_precise()), false)
  end
  if window.place and not panel.dialog then
    r.SetExtState(SETTINGS, "place_" .. panel.name, window.place, true)
  end
  r.TrackCtl_SetToolTip("", 0, 0, true)
  set_button(false)
  gfx.quit()
  if panel.dialog then
    Focus.give_back()
  end
end

-- ---------------- One step: keys ----------------

-- a key that the panel does not want
local function pass_to_reaper(key)
  if not U.keep and (Focus.before or r.BR_Win32_SetFocus) then
    Focus.give_back()
  end
  r.SetExtState(LIVE, mark("_key"), tostring(r.time_precise()), false)
  local known = U.to_reaper(key)
  if r.GetExtState(LIVE, mark("_key")) ~= "closed" then
    r.DeleteExtState(LIVE, mark("_key"), false)
  end
  if not known and U.keep then
    U.keep = nil
    Focus.give_back()
  end
end

local function panel_key(key)
  if typing_key(key) then
    return
  end
  local for_panel = panel.key and (panel.super or not Shortcuts.is_super_letter(key, M))
  if for_panel and panel.key(key) then
    return
  end
  -- A panel with the keyboard never hands on a key for deleting: it would hit the tracks and
  -- regions. Super+H arrives as Backspace, but hides tracks
  local deletes = key == KEY.delete
    or key == KEY.backspace and not Shortcuts.is_super_letter(key, M)
  if U.keep and deletes then
    return
  end
  pass_to_reaper(key)
end

local function dialog_key(key)
  -- not the Backspace, Tab or Enter it looks like
  if Shortcuts.is_ambiguous_letter(key) and not U.own_key(key, panel.command) then
    return
  end
  if Shortcuts.is_super_letter(key, M) or not typing_key(key) then
    panel.key(key)
  end
end

local function answer_key(key)
  if window.behind then
    -- covered, but the keyboard was left here: nothing in this panel, and no key for deleting goes on
    if key ~= KEY.delete and key ~= KEY.backspace then
      U.keep = nil
      Focus.give_back()
      U.to_reaper(key)
    end
  elseif swallow_since and not U.edit and M.now - swallow_since < SWALLOW_KEYS then
    if key == KEY.enter or key == KEY.escape then
      swallow_since = nil
    else
      swallow_since = M.now
    end
  elseif panel.dialog then
    dialog_key(key)
    U.dirty = true
  else
    panel_key(key)
  end
end

local function answer_keys(key)
  while key > 0 do
    answer_key(key)
    key = gfx.getchar()
    if U.ending then
      return
    end
  end
end

-- ---------------- One step: window and mouse ----------------

-- gfx.getchar(65536) tells the state of the window in these bits. The first one is always set
local STATE_KNOWN, STATE_FOCUSED, STATE_VISIBLE = 1, 2, 4

-- a docked window that is there but cannot be seen
local function is_behind(state)
  return state & (STATE_KNOWN | STATE_VISIBLE) == STATE_KNOWN and gfx.dock(-1) & 1 == 1
end

local function update_size()
  if window.has_page and U.w == gfx.w and U.h == gfx.h then
    return
  end
  U.w, U.h = floor(gfx.w), floor(gfx.h)
  window.has_page = true
  gfx.setimgdim(PAGE, U.w, U.h)
  U.dirty = true
end

-- fills U.mouse. true when a button went down or up
local function read_mouse()
  local cap, x, y = floor(gfx.mouse_cap), floor(gfx.mouse_x), floor(gfx.mouse_y)
  local down, right_down = cap & 1 ~= 0, cap & 2 ~= 0
  local right_released = M.rdown and not right_down
  M.pressed, M.released = down and not M.down, M.down and not down
  M.right = right_down and not M.rdown
  M.taken = false
  local moved = x ~= M.x or y ~= M.y
  local button_changed = M.pressed or M.released or M.right or right_released
  M.down, M.rdown, M.x, M.y = down, right_down, x, y
  M.ctrl, M.shift, M.alt = cap & 4 ~= 0, cap & 8 ~= 0, cap & 16 ~= 0
  M.wheel, M.hwheel = gfx.mouse_wheel // 1, gfx.mouse_hwheel // 1
  gfx.mouse_wheel, gfx.mouse_hwheel = 0, 0
  local on = x >= 0 and y >= 0 and x < U.w and y < U.h
  local moved_here = moved and (on or M.on or M.held)
  if moved_here or button_changed or M.wheel ~= 0 or cap ~= M.cap then
    U.dirty = true
  end
  M.on, M.cap = on, cap
  return button_changed
end

-- the typing ends with a click beside the line, and when the keyboard went to another window. What
-- was typed counts, for the thing it was typed for
local function end_typing_outside(focused)
  if U.edit and focused then
    U.edit.awake = true
  elseif U.edit and U.edit.awake then
    U.finish(true)
  end
  if not M.pressed then
    return
  end
  swallow_since = nil
  local edit = U.edit
  if not edit then
    return
  end
  local on_line = edit.x
    and mouse_within(edit.x - px(4), edit.y - px(2), edit.w + px(8), edit.h + px(4))
  if not on_line then
    U.finish(true)
  end
end

-- ---------------- One step: values and drawing ----------------

local function check_signature()
  if M.now < window.signature_at then
    return
  end
  window.signature_at = M.now + SIGNATURE_EVERY
  local signature = panel.signature(U)
  if signature ~= window.signature then
    window.signature = signature
    U.dirty = true
  end
  local dock, x, y, w, h = gfx.dock(-1, 0, 0, 0, 0)
  window.place = string.format("%d %d %d %d %d", dock, w, h, x, y)
end

-- the pass: draws the panel into the page, and its widgets answer the mouse
local function draw_page()
  gfx.dest = PAGE
  gfx.mode = 0
  Meters.clear()
  M.over, clip = nil, nil
  if U.edit then
    U.edit.seen = nil
  end
  U.rect(0, 0, U.w, U.h, C.panel)
  panel.draw(U)
  draw_popup()
  if U.edit then
    if U.edit.seen or U.edit.fresh then
      U.edit.fresh = nil
    else -- its line is gone
      U.finish(false)
      swallow_since = M.now
    end
  end
  gfx.dest = -1
  if M.done then
    M.held, M.done = nil, nil
  end
  if M.released then
    M.held = nil
  end
end

-- the page, the meters and what the mouse carries, onto the screen
local function paint()
  gfx.dest = -1
  gfx.a, gfx.mode = 1, 0
  gfx.blit(PAGE, 1, 0, 0, 0, U.w, U.h, 0, 0, U.w, U.h)
  if not U.pop then
    Meters.draw(message and message.y or U.h)
  end
  if U.over then
    U.over()
  end
end

-- ---------------- One step: a dialog that is away ----------------

-- the dialog comes back with a message, as if it was opened for the first time
local function return_from_away(text)
  gfx.ext_retina = 1
  U.sheet, window.fitted, window.has_page, window.signature = nil, nil, false, nil
  Focus.panel = nil -- the old window is gone
  M.held, M.down, M.rdown = nil, false, false
  open_dialog()
  U.say(text, true)
end

-- see U.away
local function step_away()
  if gfx.w > 0 and not away.closed then
    away.closed = true
    U.edit, U.pop = nil, nil
    gfx.quit()
    Focus.give_back()
    return
  end
  -- REAPER takes the window away and paints what was behind it
  away.wait = away.wait - 1
  if away.wait > 0 then
    return
  end
  local fn = away.fn
  away = nil
  local ok, problem = xpcall(fn, debug.traceback)
  if ok and not problem then
    U.ending = true
    return
  end
  return_from_away(ok and problem or "That did not work.")
  if not ok then
    error(problem, 0)
  end
end

-- ---------------- One step ----------------

-- false when the panel was closed
local function step()
  if away then
    step_away()
    if U.ending then
      window.open = false
      return false
    end
    return true
  end
  local before = M.now
  M.now = r.time_precise()
  M.gap = M.now - (before or M.now)
  update_scale()
  if panel.dialog then
    fit_dialog()
  end

  local key = gfx.getchar()
  if key < 0 then -- closed with its tab or by the window manager
    window.open = false
    save_open(false)
    return false
  end
  window.behind = is_behind(gfx.getchar(65536))
  if window.behind and U.edit then
    U.finish(true)
  end
  answer_keys(key)
  if U.ending then
    window.open = false
    return false
  end

  update_size()
  if U.w < 8 or U.h < 8 then
    gfx.update()
    return true
  end
  -- asked again: a key may have changed it
  local state = gfx.getchar(65536)
  U.focused = state & STATE_FOCUSED ~= 0
  -- a covered panel is brought to the front by its key instead of being closed
  window.behind = is_behind(state)
  U.covered = window.behind
  Focus.remember(U.focused)

  local button_changed = read_mouse()
  end_typing_outside(U.focused)
  check_signature()
  if message and M.now > message.till then
    U.say()
  end
  if panel.step then
    panel.step(U)
  end

  local drawn = false
  if U.dirty then
    U.dirty = false
    draw_page()
    drawn = true
  end
  if U.ending then
    window.open = false
    return false
  end
  if Meters.step(M.now) or drawn then
    paint()
  end
  step_tip(drawn)

  local button_released = M.released or button_changed and not M.rdown
  if button_released and not U.edit and not M.held and not U.keep then
    Focus.give_back()
  end
  gfx.update()
  return true
end

-- ---------------- Faults ----------------

-- where the tests look for a fault, which nobody sees otherwise. The file is only written in the lab
local function report_fault(text, is_first)
  r.SetExtState(LIVE, mark("_fault"), text, false)
  local path = os.getenv("REAPERTINO_FAULTS")
  local file = path and is_first and io.open(path, "a")
  if file then
    file:write(panel.name, ": ", (text:gsub("%s*\n%s*", " | ")), "\n")
    file:close()
  end
end

-- never a dead window: forget what was going on, the next step tries again
local function forget_all()
  if U.edit then
    swallow_since = r.time_precise()
  end
  gfx.dest = -1
  M.held, U.pop, U.edit, U.over = nil, nil, nil, nil
  U.dirty = true
end

local faults = 0 -- one after another
local function loop()
  local ok, res = xpcall(step, debug.traceback)
  if ok and res == false then
    return
  end
  if ok then
    faults = 0
  else
    report_fault(tostring(res), faults == 0)
    forget_all()
    faults = faults + 1
    if faults > MOST_FAULTS then -- a fault that stays ends the panel with its message
      error(res, 0)
    end
  end
  r.defer(loop)
end

-- Opens the panel and runs until it is closed. A second start of the same command closes it. Fields:
--   name       for the settings, never change it
--   title      of the window and its tab. The window is found by it
--   command    the name of its action: "INSPECTOR" is _RSREAPERTINO_INSPECTOR
--   w, h       size at first
--   dock       number of the docker it is in at first
--   float      true: a window of its own at first
--   draw       function that draws everything, see above
--   signature  function that returns a text with everything that is shown
--   key        function(key), for keys while nothing is typed: see U.KEY. true when the panel has used
--              the key, else it goes to REAPER
--   super      true: key gets Super with a letter as well, which else belongs to REAPER
--   step       function that is called each time round, for work in the background
--   dialog     true: a window like New Tracks. It has the size that the function size returns (w, h),
--              stands in the middle of the main window, is never opened by itself, has the whole
--              keyboard (key gets what is not typed into a line, nothing goes to REAPER) and ends
--              with U.close()
function U.run(definition)
  panel = definition
  Focus.title = panel.title
  r.set_action_options(3) -- a second start ends the first copy (1) and starts a new one (2)
  if was_open() then
    save_open(false)
    set_button(false)
    return
  end
  save_open(true)
  set_button(true)
  gfx.ext_retina = 1
  if panel.dialog then
    Focus.before = r.BR_Win32_GetFocus and r.BR_Win32_GetFocus() or nil
    U.keep = true
    open_dialog()
  else
    open_panel()
  end
  r.atexit(at_exit)
  U.dirty = true
  loop()
end

return U
