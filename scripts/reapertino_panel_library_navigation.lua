-- Moving around in the library panel: which view and folder is open, which entry is chosen, and
-- how the panel follows the selected track.
local Library = ...
local r = reaper
local ui, Sounds, Icons = Library.ui, Library.Sounds, Library.Icons
local state, views = Library.state, Library.views
local is_track, is_instrument_track = Library.is_track, Library.is_instrument_track
local max, min = math.max, math.min

-- ---------------- Scrolling ----------------

-- The first shown row, so that no empty rows are shown.
local function limit_scroll(row_count, scroll)
  return max(0, min(row_count - state.rows_shown, scroll))
end
Library.limit_scroll = limit_scroll

-- The first shown row, so that row i can be seen. in_middle: with rows around it when it was
-- outside.
local function reveal(i, row_count, scroll, in_middle)
  local margin = in_middle and state.rows_shown // 2 or 0
  if i <= scroll then
    scroll = i - 1 - margin
  elseif i > scroll + state.rows_shown then
    scroll = i - state.rows_shown + margin
  end
  return limit_scroll(row_count, scroll)
end
Library.reveal = reveal

-- ---------------- Columns ----------------

-- Opens these folders in the columns.
local function open_path(path, column)
  local view = Library.view()
  local is_same = #path == #view.path
  for i, folder in ipairs(path) do
    if view.path[i] ~= folder then
      is_same = false
      view.scroll[i + 1] = 0
    end
  end
  view.path, view.column = path, column or #path
  if not is_same then
    view.chosen = nil
    for i = #path + 2, #view.scroll do
      view.scroll[i] = 0
    end
  end
  ui.dirty = true
end
Library.open_path = open_path

-- Opens a folder of one column; the folders in the columns before it stay open.
function Library.open_folder(column, folder)
  local path = table.move(Library.view().path, 1, column - 1, 1, {})
  path[column] = folder
  open_path(path, column)
end

-- Closes the folders behind this column.
function Library.close_after(column)
  local view = Library.view()
  for i = #view.path, column + 1, -1 do
    view.path[i] = nil
  end
end

local function open_category(key)
  local category = Sounds.category[key]
  if category and category.parent then
    open_path({ category.parent, key })
  else
    open_path({ key })
  end
end

-- ---------------- The sound of the track ----------------

-- The kinds that fit the icon or the name of the track, the best one first.
local function fitting_categories()
  local symbol = Icons.hand(state.track)
  if symbol == "" then
    symbol = Icons.by_name(state.track)
  end
  local categories = Sounds.for_symbol(symbol)
  -- "Lead Synth": leads
  if categories[1] == "syn" then
    local by_name = Sounds.sort_in(Library.track_name(state.track), true)
    if by_name ~= "syn_other" then
      table.insert(categories, 1, by_name)
    end
  end
  return categories
end

-- Opens the kind of the track's sound, or without one a kind that fits the track.
local function open_category_of_track(sound)
  local path = views.sounds.path
  local last = path[#path]
  if sound then
    local is_open = last == sound.cat or last == "fav" and Sounds.favorites()[sound.id]
    if not is_open then
      open_category(sound.cat)
    end
  elseif is_instrument_track(state.track) then
    local is_used = Library.used_categories()
    for _, category in ipairs(fitting_categories()) do
      if is_used[category] then
        if path[1] ~= category and last ~= category then
          open_category(category)
        end
        return
      end
    end
  end
end

local function reveal_in_list(id, jump)
  local place = id and state.place_of[id]
  if place then
    state.list_scroll = reveal(place, #state.items, state.list_scroll, true)
  elseif jump then
    state.list_scroll = 0
  end
end

local function reveal_in_columns(id, jump)
  local view, columns = views.sounds, state.column_rows
  local last = #columns
  local place = id and Library.find_row(columns[last], id)
  if place then
    view.scroll[last] = reveal(place, #columns[last], view.scroll[last] or 0, true)
  elseif jump then
    view.scroll[last] = 0
  end
  if not jump then
    return
  end
  for column, folder in ipairs(view.path) do
    local row = Library.find_row(columns[column], folder)
    if row then
      view.scroll[column] = reveal(row, #columns[column], view.scroll[column] or 0, true)
    end
  end
  if place then
    view.column = last
  end
end

-- Marks the sound of the track. jump: goes to its kind, or to one that fits the track.
local function show_current(jump)
  if state.page ~= "sounds" then
    return
  end
  local id = state.current.id
  local sound = id and Sounds.find(id)
  if jump and not Library.is_one_list() then
    open_category_of_track(sound)
  end
  Library.update_lists()
  views.sounds.chosen = id
  if Library.is_one_list() then
    reveal_in_list(id, jump)
  else
    reveal_in_columns(id, jump)
  end
end
Library.show_current = show_current

-- ---------------- Views ----------------

-- The search of the loops while a new track shows the instruments: {query, filters, scroll}
local kept_loop_search

-- Takes away the filters that the new view does not have.
local function fit_filters(page)
  local filters = state.filters
  if page == "loops" or state.page == "loops" then
    filters = { favorites = filters.favorites, mine = filters.mine }
  elseif page == "sounds" or page == "fx" then
    filters.type = nil
  end
  local category = filters.category
  if page == "loc" then
    filters.category = nil
  elseif category and page ~= "all" then
    local is_effect = category:sub(1, 3) == "fx:"
    if is_effect ~= (page == "fx") then
      filters.category = nil
    end
  end
  if page == "fx" then
    filters.plugin, filters.mine, filters.favorites = nil, nil, nil
  end
  state.filters = filters
end

-- Shows another view: "all", "sounds", "fx", "loops", or "loc" with its folder.
local function show_view(page, folder)
  if page == state.page and folder == state.folder then
    return
  end
  fit_filters(page)
  state.page, state.folder = page, folder
  -- not remembered: the key of the library opens the library, that of the loops the loops
  if page ~= "loc" and page ~= "loops" then
    Library.setting("page", page)
  end
  state.list_scroll = 0
  if page == "loops" and kept_loop_search then
    if state.query == "" then
      state.query, state.filters, state.list_scroll = table.unpack(kept_loop_search)
    end
    kept_loop_search = nil
  end
  ui.dirty = true
  ui.say()
  if page == "sounds" then
    show_current(true)
  end
end
Library.show_view = show_view

-- Shows a view for a new track, called through reapertino_core.lua (open_library). A search in
-- another view would hide the instruments.
function Library.show_for_new_track(page)
  if ui.edit then
    ui.finish(true)
  end
  ui.pop = nil
  if state.page ~= page then
    local loop_search
    if state.page == "loops" then
      loop_search = { state.query, state.filters, state.list_scroll }
    end
    state.query = ""
    show_view(page)
    kept_loop_search = loop_search or kept_loop_search
  end
  ui.show()
  ui.dirty = true
end

-- Link to Selection: shows the view for this kind of track.
function Library.follow_track()
  local track, page = state.track, state.page
  if not state.link or not is_track(track) or page ~= "sounds" and page ~= "fx" then
    return
  end
  -- a search or a filter is not taken away
  if state.columns and Library.is_one_list() then
    return
  end
  if Library.is_master(track) then
    show_view("fx")
    return
  end
  if Sounds.place(track) >= 0 then
    show_view("sounds")
    return
  end
  local item = r.GetTrackMediaItem(track, 0)
  local take = item and r.GetActiveTake(item)
  if take then
    show_view(r.TakeIsMIDI(take) and "sounds" or "fx")
  end
end

-- ---------------- Search and order ----------------

function Library.search(text)
  state.query = text
  state.list_scroll = 0
  ui.dirty = true
  if text == "" then
    show_current(false)
  end
end

-- column nil: the same as before
function Library.sort_by(column, descending)
  state.sort, state.sort_down = column or state.sort, descending
  Library.setting("sort", state.sort)
  Library.setting("down", descending and 1 or 0)
  state.list_scroll = 0
  ui.dirty = true
end

function Library.sort_loops_by(column, descending)
  state.loop_sort, state.loop_sort_down = column or state.loop_sort, descending
  Library.setting("loops_sort", state.loop_sort)
  Library.setting("loops_down", descending and 1 or 0)
  state.list_scroll = 0
  ui.dirty = true
end
