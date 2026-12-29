-- What a click on a line and a key do in the list editors. A part of reapertino_panel_lists.lua.
return function(panel)
  local r = reaper
  local U, Data, Rows, Edits = panel.ui, panel.data, panel.Rows, panel.Edits
  local Columns, Drag, Typing, Menus = panel.Columns, panel.Drag, panel.Typing, panel.Menus
  local Mouse, KEY, px = U.mouse, U.KEY, U.px
  local max, min = math.max, math.min
  local Input = {}

  -- keys that the toolkit has no name for
  local KEY_HOME, KEY_END = 1752132965, 6647396
  local KEY_BACKSPACE, KEY_TAB = 8, 9
  -- Ctrl and a letter comes as the number of the letter
  local KEY_CTRL_A, KEY_CTRL_C, KEY_CTRL_V, KEY_CTRL_X = 1, 3, 22, 24

  -- ---------------- Mouse ----------------

  local function set_lead_and_anchor(index)
    panel.anchor = index
    Rows.set_lead(index)
  end

  -- Selects as Ctrl, Shift or a plain click want it. Returns false when a line was taken out.
  local function select_by_click(row, index)
    if Mouse.ctrl and not Mouse.shift then
      local was_selected = Rows.is_selected(row)
      Rows.choose_where(function(other)
        if other == row then
          return not was_selected
        end
        return Rows.is_selected(other)
      end)
      set_lead_and_anchor(index)
      return not was_selected
    elseif Mouse.shift and not Mouse.alt then
      Rows.choose_range(index)
      Rows.set_lead(index)
    else
      if not Rows.is_selected(row) then
        Rows.choose_only(index)
      end
      set_lead_and_anchor(index)
    end
    return true
  end

  local function open_or_explain(row)
    if row.is_midi then
      Rows.open_region(row.it)
    else
      U.say("This is an audio region: only MIDI regions have events.")
    end
  end

  -- A double-click opens a region, asks for a colour, or types.
  local function double_click(row, column)
    Mouse.held = nil
    panel.drag = nil
    if Mouse.ctrl or Mouse.shift then
      return
    end
    local what = column and Columns.meaning(row, column)
    if panel.list() == "regions" and what ~= "t" and what ~= "len" then
      open_or_explain(row)
    elseif what == "color" then
      Edits.choose_marker_color()
    elseif what then
      Rows.choose({ [row] = true })
      Typing.begin(column.key)
    end
  end

  -- The button goes down on a line. column: nil beside the columns
  function Input.press(index, column, is_double)
    U.keep = true
    if not select_by_click(panel.rows[index], index) then
      return
    end
    -- selecting may have read the list again
    local row = panel.rows[panel.lead.index]
    if is_double then
      double_click(row, column)
    elseif column and Columns.meaning(row, column) and not Mouse.ctrl then
      Drag.start(row, column, Columns.part_at(row, column, Mouse.x))
    end
  end

  -- Is the mouse on the arrows at the right side of a cell?
  local function is_on_arrows(column, width)
    local right = column.x + Columns.used_width(column)
    return Mouse.x >= right - px(width) and Mouse.x < right
  end

  -- Cells that do something of their own. Returns true when this was one of them.
  local function click_cell(row, column)
    local what = Columns.meaning(row, column)
    local x, y = Mouse.x, Mouse.y
    if what == "mute" then
      Edits.mute(Rows.selected(row), not Rows.is_muted(row))
    elseif what == "open" and row.is_midi then
      Mouse.last_id = "" -- the next click is no double-click
      Rows.open_region(row.it)
    elseif what == "controller" and is_on_arrows(column, 18) then
      U.menu(Menus.controllers(row), x, y)
    elseif what == "value" and row.is_key then
      U.menu(Menus.keys(), x, y)
    elseif what == "value" and x >= column.x + Columns.used_width(column) - px(22) then
      U.menu(Menus.signatures(row), x, y)
    elseif what == "curve" then
      U.menu(Menus.curves(row), x, y)
    elseif what == "color" then
      Mouse.last_id = ""
      U.menu(Menus.marker_color(row), x, y)
    else
      return false
    end
    return true
  end

  -- A click without a drag. row: nil below the last line
  function Input.click(row, column)
    if Mouse.ctrl or Mouse.shift then
      return
    end
    if not row then
      Rows.choose({})
      return
    end
    if column and click_cell(row, column) then
      return
    end
    if #Rows.selected() > 1 then
      Rows.choose({ [row] = true })
    end
    if panel.page == "marker" then
      r.SetEditCurPos2(0, row.position, true, true)
    end
  end

  function Input.right_click(index)
    if not Rows.is_selected(panel.rows[index]) then
      Rows.choose_only(index)
      set_lead_and_anchor(index)
    end
    U.keep = true
    U.menu(Menus.edit())
  end

  -- ---------------- Keyboard ----------------

  -- Goes to a line. Shift selects up to there.
  local function go_to(index)
    if #panel.rows == 0 then
      return
    end
    index = max(1, min(#panel.rows, index))
    if Mouse.shift then
      Rows.choose_range(index)
    else
      Rows.choose_only(index)
      panel.anchor = index
    end
    Rows.set_lead(index)
  end

  local function go_by(count)
    local row = panel.rows[panel.lead.index]
    -- nothing selected: the line of the keyboard itself
    if row and not Rows.is_selected(row) then
      count = 0
    end
    go_to(panel.lead.index + count)
  end

  -- Types in the first column that can be changed.
  local function type_in_first_column()
    Typing.begin("t")
    if not U.edit then
      Typing.begin(panel.page == "signature" and "value" or "bpm")
    end
  end

  -- Returns true when the key was for the list, else REAPER gets it.
  local function control_key(key)
    if Mouse.alt or Mouse.shift then
      return false
    end
    local is_events = panel.list() == "events"
    if key == KEY_CTRL_A then
      Edits.select_all()
    elseif key == KEY_CTRL_C and is_events then
      Edits.copy()
    elseif key == KEY_CTRL_X and is_events then
      Edits.cut()
    elseif key == KEY_CTRL_V and is_events then
      Edits.paste_at_playhead()
    else
      -- Ctrl+Tab does nothing
      return key == KEY_TAB
    end
    return true
  end

  local function plain_key(key)
    local list = panel.list()
    local lead = panel.rows[panel.lead.index]
    local can_open = list == "regions" and lead and lead.is_midi
    local page = max(1, panel.visible_rows - 1)
    if key == KEY.up then
      go_by(-1)
    elseif key == KEY.down then
      go_by(1)
    elseif key == KEY.pageup then
      go_by(-page)
    elseif key == KEY.pagedown then
      go_by(page)
    elseif key == KEY_HOME then
      go_to(1)
    elseif key == KEY_END then
      go_to(#panel.rows)
    elseif key == KEY_BACKSPACE or key == KEY.delete then
      Edits.delete()
    elseif key == KEY.enter and can_open then
      Rows.open_region(lead.it)
    elseif key == KEY.enter or key == KEY_TAB then
      type_in_first_column()
    elseif key == KEY.right and list == "regions" then
      if can_open then
        Rows.open_region(lead.it)
      end
    elseif key == KEY.left and list == "events" then
      Rows.close_region()
    elseif key == KEY.escape and U.said() then
      U.say()
    else
      return false
    end
    return true
  end

  -- Returns true when the key was for the list.
  function Input.key(key)
    Typing.read_modifiers()
    if panel.drag and key == KEY.escape then
      Drag.cancel()
      return true
    end
    local is_control_letter = key < 27
      and key ~= KEY_BACKSPACE
      and key ~= KEY_TAB
      and key ~= KEY.enter
    if Mouse.ctrl or is_control_letter then
      return control_key(key)
    elseif Mouse.alt then
      return false
    end
    return plain_key(key)
  end

  return Input
end
