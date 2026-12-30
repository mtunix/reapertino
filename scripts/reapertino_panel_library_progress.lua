-- How far the searches for sounds and loops are: a bar below the lists of the library panel that
-- counts, with a button that ends them. Short searches show nothing.
local Library = ...
local ui, Sounds, Loops = Library.ui, Library.Sounds, Library.Loops
local state = Library.state
local colors, px = ui.c, ui.px

-- seconds until a search shows how far it is, and from one text to the next
local SHOW_AFTER, SHOW_EVERY = 1.5, 0.25

-- when the text is made the next time; nil when no search is going on
local next_text_time

function Library.is_looking_for_files()
  return Sounds.scanning() ~= nil or Loops.scanning() ~= nil
end

-- Is the text about the loops? Both searches may be going on.
local function is_about_loops()
  return Loops.progress() ~= nil and (state.page == "loops" or not Sounds.scanning())
end

-- What the searches have found stays in the lists.
function Library.stop_searches()
  if not Library.is_looking_for_files() then
    return
  end
  local message = "The search is stopped. What it has found stays in the list."
  if is_about_loops() then
    local _, all = Loops.progress()
    message = all
        and "The search is stopped. What it has read stays in the list, the next one reads the rest."
      or "The search is stopped before it has read any loops. The list stays as it was."
  end
  Sounds.halt()
  Loops.halt()
  ui.say(message, false, 6)
end

local function progress_text()
  local count_text = Library.count_text
  if is_about_loops() then
    local count, all = Loops.progress()
    if all then
      return ("Reading new loops: %s of %s"):format(count_text(count), count_text(all))
    end
    return ("Looking for loops: %s files"):format(count_text(count))
  end
  return ("Looking for sounds: %s files"):format(count_text(Sounds.scanning() or 0))
end

-- Keeps state.progress up to date: the text that is shown, or nil.
function Library.step_progress(now)
  local is_looking = Library.is_looking_for_files()
  if is_looking ~= (next_text_time ~= nil) then
    next_text_time = is_looking and now + SHOW_AFTER or nil
    state.progress = nil
    ui.dirty = true
  end
  if is_looking and now >= next_text_time then
    next_text_time = now + SHOW_EVERY
    local text = progress_text()
    if text ~= state.progress then
      state.progress = text
      ui.dirty = true
    end
  end
end

function Library.draw_progress(x, y, w, h)
  ui.rect(x, y, w, h, colors.b_foot)
  ui.rect(x, y, w, 1, colors.b_line)
  local button_width = ui.width("Stop", 11) + px(18)
  local button_x = ui.w - px(8) - button_width
  local button_y = y + (h - px(Library.BUTTON_HEIGHT)) // 2 + 1
  local text_width = button_x - x - px(16)
  ui.text(state.progress, x + px(8), y + 1, text_width, h - 1, 11, colors.b_path)
  local stop = Library.button("stop_search", button_x, button_y, button_width, {
    text = "Stop",
    tip = "Ends the search. What it has found stays in the list",
  })
  if stop.click then
    Library.stop_searches()
  end
end
