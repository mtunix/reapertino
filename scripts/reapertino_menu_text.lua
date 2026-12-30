-- Turns a list of menu entries into the text that gfx.showmenu wants. Used by the panels
-- (reapertino_ui.lua) and by commands that open a menu without a window.
--
-- The list: entries {"Name", function, on = tick, off = grey, sub = list of a menu inside}, or
-- {"-"} for a line. Returned as a function: menu_text(list) gives the text and the functions of the
-- entries, in the order in which gfx.showmenu counts them.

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

return function(list)
  local actions = {}
  return table.concat(menu_entries(list, actions), "|"), actions
end
