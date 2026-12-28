-- Smart Controls, part of the panel: the list with a search field where a parameter is chosen.
-- Loaded by reapertino_panel_smart.lua.
local max, min = math.max, math.min

local FIELD_ID = "choose" -- of the search field
local KEY_ENTER = 13
-- sizes in pixels at 100%
local LARGEST_W, LARGEST_H = 330, 360
local LINE_H = 20
local LIST_TOP, LIST_BOTTOM = 36, 4 -- room above and below the list

return function(Panel)
  local U, E = Panel.ui, Panel.engine
  local C, M, px = U.c, U.mouse, U.px

  local function add_params(entries, block)
    if not E.is_online(block) then
      return
    end
    local scan = E.scan(Panel.strip, block.f)
    local has_title = false
    for param = 0, block.count - 1 do
      local name, ident = scan.name[param] or "", scan.ident[param] or ""
      if not E.useless(name) and not ident:find(":bypass$") and not ident:find(":delta$") then
        if not has_title then
          entries[#entries + 1] = { title = block.name }
          has_title = true
        end
        entries[#entries + 1] = {
          block = block,
          param = param,
          name = E.tidy(name),
          searched = (name .. " " .. block.name):lower(),
        }
      end
    end
  end

  -- all parameters that can be chosen, those of the first block on top. A list of
  -- {title = name of a plug-in} and {block, param, name, searched = text for the search}
  local function all_entries(first_block)
    local entries = {}
    if first_block then
      add_params(entries, first_block)
    end
    for _, block in ipairs(Panel.layout.blocks) do
      if not first_block or block.guid ~= first_block.guid then
        add_params(entries, block)
      end
    end
    return entries
  end

  local function has_all_words(text, words)
    for _, word in ipairs(words) do
      if not text:find(word, 1, true) then
        return false
      end
    end
    return true
  end

  -- the entries with all words of the query; the titles only of plug-ins with a hit
  local function find_entries(entries, query)
    local words = {}
    for word in query:lower():gmatch("%S+") do
      words[#words + 1] = word
    end
    local found, title = {}, nil
    for _, entry in ipairs(entries) do
      if entry.title then
        title = entry
      elseif has_all_words(entry.searched, words) then
        if title then
          found[#found + 1] = title
          title = nil
        end
        found[#found + 1] = entry
      end
    end
    return found
  end

  -- Opens the list. title: text of the empty search field; first_block: the plug-in whose parameters
  -- stand on top, or nil; done(block, param) gets the parameter that was chosen
  function Panel.choose_parameter(title, first_block, done)
    local entries = all_entries(first_block)
    if #entries == 0 then
      U.say("There is no parameter to choose.")
      return
    end
    local w, h = min(px(LARGEST_W), U.w - px(16)), min(px(LARGEST_H), U.h - px(8))
    local line_h = px(LINE_H)
    local visible = (h - px(LIST_TOP) - px(LIST_BOTTOM)) // line_h
    -- the entries that are shown now, how many are scrolled away, the marked one, the query that
    -- they were made for
    local found, scrolled, marked, query = {}, 0, 1, nil

    local function search(text)
      query = text
      found, scrolled, marked = find_entries(entries, text), 0, 1
      while found[marked] and found[marked].title do
        marked = marked + 1
      end
    end

    local function choose(entry)
      U.finish(false)
      U.pop = nil
      U.dirty = true
      if entry and entry.block then
        done(entry.block, entry.param)
      end
    end

    -- the next entry in this direction (-1 or 1) that is no title
    local function move_mark(direction)
      local next_one = marked + direction
      while found[next_one] and found[next_one].title do
        next_one = next_one + direction
      end
      if found[next_one] then
        marked = next_one
        local first_visible = marked - 1
        if marked == 2 then
          first_visible = 0 -- the title above it as well
        end
        scrolled = max(0, min(scrolled, first_visible), marked - visible)
      end
    end

    local function start_typing(text)
      U.type(FIELD_ID, text, nil)
      U.edit.all = false
      U.edit.stop = function()
        if not M.pressed then
          U.pop = nil
        end
      end
      U.edit.keys = function(key)
        if key == KEY_ENTER then
          choose(found[marked])
        elseif key == U.KEY.up then
          move_mark(-1)
        elseif key == U.KEY.down then
          move_mark(1)
        else
          return false
        end
        return true
      end
    end

    local function draw_field(x, y)
      U.box(x + px(8), y + px(8), w - px(16), px(22), px(6), C.field)
      U.icon("lens", x + px(12), y + px(8), px(16), px(22), 0.6)
      if query == "" then
        U.text(title, x + px(32), y + px(8), w - px(48), px(22), 11, C.faint)
      end
      U.typing(FIELD_ID, x + px(32), y + px(8), w - px(46), px(22), 11, C.text)
    end

    -- one parameter with its value. true: it was clicked
    local function draw_entry(number, x, y)
      local entry = found[number]
      local answer = U.hit(FIELD_ID .. number, x + px(4), y, w - px(8), line_h)
      if number == marked then
        U.box(x + px(4), y, w - px(8), line_h, px(4), C.select)
      elseif answer.over then
        U.box(x + px(4), y, w - px(8), line_h, px(4), C.hover, 0.07)
      end
      local value = ""
      if E.there(Panel.strip, entry.block) then
        value = E.text_now(Panel.strip, entry.block.f, entry.param)
      end
      local value_w = min(px(110), U.width(value, 11))
      U.text(entry.name, x + px(20), y, w - px(44) - value_w, line_h, 11, C.text)
      U.text(value, x + w - px(14) - value_w, y, value_w, line_h, 11, C.dim, "r")
      return answer.click
    end

    local function draw(x, y)
      if not U.edit and U.focused and not M.down then
        start_typing(query or "")
      end
      if U.edit and U.edit.text ~= query then
        search(U.edit.text)
      end
      draw_field(x, y)
      local top = y + px(LIST_TOP)
      if #found == 0 then
        U.text("Nothing found", x, top, w, px(40), 11, C.dim, "c")
      end
      scrolled = max(0, min(scrolled, #found - visible))
      for line = 1, min(visible, #found - scrolled) do
        local number = scrolled + line
        local line_y = top + (line - 1) * line_h
        if found[number].title then
          U.bold(found[number].title, x + px(12), line_y, w - px(24), line_h, 11, C.dim)
        elseif draw_entry(number, x, line_y) then
          choose(found[number])
          return
        end
      end
      if #found > visible then
        Panel.scroll_thumb(x + w, top, visible * line_h, scrolled, visible, #found)
      end
      if U.inside(x, y, w, h) and M.wheel ~= 0 then
        scrolled = max(0, min(scrolled - U.take_wheel() // 40, #found - visible))
        U.dirty = true
      end
    end

    search("")
    -- at once: else the toolkit gives the keyboard back to REAPER when the button goes down
    start_typing("")
    local x = (U.w - w) // 2
    if Panel.inspector_open then
      x = px(20)
    end
    U.popup(x, px(Panel.HEADER_H), w, h, draw)
  end
end
