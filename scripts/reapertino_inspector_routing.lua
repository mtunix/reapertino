-- Where the sound of a channel strip goes: its output, its sends with their level, and the groups
-- the track belongs to. Where they stand is decided in reapertino_inspector_strip.lua.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

local ACTION_MASTER_ROUTING = 42235 -- Track: View routing and I/O for master track
local ACTION_TRACK_ROUTING = 40293 -- Track: View routing and I/O for current/last touched track
local ACTION_GROUP_SETTINGS = 40772 -- Track: Set track grouping parameters...

return function(inspector)
  local U, common = inspector.U, inspector.common
  local COLOR, mouse, px = U.c, U.mouse, U.px
  local DARK = U.look.variant == "dark13"
  local SLOT, ROUND = common.SLOT, common.ROUND
  local selected_with, track_name = common.selected_with, common.track_name
  local routing = {}

  -- The track whose send was clicked last: its strip stands at the right in place of the output.
  -- nil: the output
  routing.shown_bus = nil

  -- ---------------- Output ----------------
  local function open_output_menu(track, x, y)
    local function set_main_send(value)
      return function()
        common.change_each("Track output", selected_with(track), function(each_track)
          r.SetMediaTrackInfo_Value(each_track, "B_MAINSEND", value)
        end)
      end
    end
    local is_on = common.track_value(track, "B_MAINSEND") == 1
    local stack = r.GetParentTrack(track)
    local output = stack and track_name(stack) .. " (its stack)" or "Stereo Out"
    U.menu({
      { output, set_main_send(1), on = is_on },
      { "No Output (sends only)", set_main_send(0), on = not is_on },
      { "-" },
      {
        "Show All Routing…",
        function()
          U.change("Select track", function()
            r.SetOnlyTrackSelected(track)
          end)
          r.Main_OnCommand(ACTION_TRACK_ROUTING, 0)
        end,
      },
    }, x, y)
  end

  function routing.output(id, track, x, y, width)
    local height = px(SLOT)
    local _, name = common.output_of(track)
    if track == r.GetMasterTrack(0) then
      local look = { color = DARK and COLOR.empty, ink = COLOR.value }
      if common.button(id, x, y, width, height, name, "Hardware outputs", look).click then
        r.Main_OnCommand(ACTION_MASTER_ROUTING, 0)
      end
    elseif common.button(id, x, y, width, height, name, "Output").press then
      mouse.held = nil
      open_output_menu(track, x, y + height)
    end
  end

  -- ---------------- New sends ----------------
  local MENU_PART = 30 -- tracks in one menu

  local function is_inside(track, stack)
    while track do
      if track == stack then
        return true
      end
      track = r.GetParentTrack(track)
    end
    return false
  end

  -- The tracks a send can go to: those that receive from others already stand first, the rest in menus
  -- of 30. pick(track), or pick(nil) for a new one
  local function bus_menu(track, pick)
    local buses, others = {}, {}
    for i = 0, r.CountTracks(0) - 1 do
      local other = r.GetTrack(0, i)
      -- not into the stack it stands in: its sound goes there anyway
      if other ~= track and not is_inside(track, other) then
        local receives = r.GetTrackNumSends(other, -1) > 0
        table.insert(receives and buses or others, {
          ("%d  %s"):format(i + 1, track_name(other)),
          function()
            pick(other)
          end,
          number = i + 1,
        })
      end
    end

    local menu = buses
    if #buses > 0 then
      menu[#menu + 1] = { "-" }
    end
    for first = 1, #others, MENU_PART do
      local last = min(first + MENU_PART - 1, #others)
      local part = table.move(others, first, last, 1, {})
      local name = "Tracks"
      if #others > MENU_PART then
        name = ("Tracks %d to %d"):format(others[first].number, others[last].number)
      end
      menu[#menu + 1] = { name, sub = part }
    end
    menu[#menu + 1] = { "-" }
    menu[#menu + 1] = {
      "New Bus",
      function()
        pick(nil)
      end,
    }
    return menu
  end

  -- a new track at the end, "Bus 1" or the next number that is free
  local function add_bus()
    local count = r.CountTracks(0)
    r.InsertTrackAtIndex(count, true)
    local bus = r.GetTrack(0, count)
    local used, number = {}, 1
    for i = 0, count - 1 do
      used[track_name(r.GetTrack(0, i)):lower()] = true
    end
    while used["bus " .. number] do
      number = number + 1
    end
    r.GetSetMediaTrackInfo_String(bus, "P_NAME", "Bus " .. number, true)
    return bus
  end

  local function new_send_menu(track)
    return bus_menu(track, function(bus)
      U.change("New send", function()
        bus = bus or add_bus()
        for _, each_track in ipairs(selected_with(track)) do
          if each_track ~= bus then
            r.CreateTrackSend(each_track, bus)
          end
        end
      end)
    end)
  end

  -- ---------------- A send ----------------
  -- the values of I_SENDMODE
  local POST_PAN, PRE_PLUGINS, PRE_FADER = 0, 1, 3

  local function open_send_menu(track, send)
    local function setter(undo, key, value)
      return function()
        U.change(undo, function()
          r.SetTrackSendInfo_Value(track, 0, send.index, key, value)
        end)
      end
    end
    local function mode_entry(name, mode)
      return { name, setter("Send mode", "I_SENDMODE", mode), on = send.mode == mode }
    end
    U.menu({
      {
        "No Send",
        function()
          U.change("Remove send", function()
            r.RemoveTrackSend(track, 0, send.index)
          end)
        end,
      },
      { "-" },
      { "Mute", setter("Mute send on/off", "B_MUTE", send.muted and 0 or 1), on = send.muted },
      { "-" },
      mode_entry("Post Pan", POST_PAN),
      mode_entry("Pre Fader", PRE_FADER),
      mode_entry("Pre Plug-ins", PRE_PLUGINS),
      { "-" },
      { "New Send", sub = new_send_menu(track) },
      {
        "Go to " .. track_name(send.target),
        function()
          U.change("Select track", function()
            r.SetOnlyTrackSelected(send.target)
            r.SetMixerScroll(send.target)
          end)
        end,
      },
    })
  end

  local function draw_send_name(id, track, send, x, y, width)
    local height = px(SLOT)
    local name = track_name(send.target)
    local tip = "Send to " .. name .. "\nClick: show this bus at the right. Right-click: menu"
    local hit = U.hit(id, x, y, width, height, tip)
    U.box(x, y, width, height, px(ROUND), send.muted and COLOR.button or COLOR.fx)
    if hit.over then
      U.box(x, y, width, height, px(ROUND), COLOR.hover, 0.1)
    end
    if routing.shown_bus == send.target then
      local mark_width = max(1, px(1.5))
      U.rect(x + width - px(3), y + px(5), mark_width, height - px(10), COLOR.button_text)
    end
    local ink = send.muted and COLOR.dim or COLOR.button_text
    U.text(name, x + px(3), y, width - px(6), height, 11, ink, "c")
    if hit.click then
      if routing.shown_bus == send.target then
        routing.shown_bus = nil
      else
        routing.shown_bus = send.target
      end
      U.dirty = true
    end
    if hit.right then
      open_send_menu(track, send)
    end
  end

  -- The last argument of SetTrackSendUIVol: while dragging, and the end of it (REAPER ignores the
  -- value then), or one change by itself.
  local DRAGGING, DRAG_END, AT_ONCE = 0, 1, -1
  local HIGHEST_SEND = 12 -- dB
  local PIXELS_FOR_ALL, PIXELS_FOR_ALL_FINE = 150, 1200 -- from the lowest to the highest value

  -- The knob uses the fader law of REAPER: half way up is about -16 dB.
  local function from_knob(place)
    return common.from_db(r.SLIDER2DB(place * 1000))
  end

  local function type_send_level(track, send)
    local old = string.format("%.1f", common.to_db(send.volume))
    local ok, typed = r.GetUserInputs("Send Level", 1, "dB:,separator=\n", old)
    if not ok or typed == old then
      return
    end
    local db = common.parse_number(typed)
    if db then
      local volume = common.from_db(min(HIGHEST_SEND, db))
      r.SetTrackSendUIVol(track, send.ui_index, volume, AT_ONCE)
    end
  end

  local function draw_send_knob(id, track, send, x, y, size)
    local height = px(SLOT)
    local tip = "Send level: "
      .. r.mkvolstr("", send.volume)
      .. "\nDrag, double-click to type, Alt-click for 0 dB"
    local hit = U.hit(id .. "_level", x, y, size, height, tip)
    local place = r.DB2SLIDER(common.to_db(send.volume)) / 1000
    local LAST_FRAME = 60 -- of the picture
    local frame = floor(place * LAST_FRAME + 0.5)
    U.image("sendknob", x, y + (height - size) // 2, send.muted and 0.5 or 1, frame)

    if hit.press and mouse.alt then
      r.SetTrackSendUIVol(track, send.ui_index, 1, AT_ONCE)
      mouse.held = nil
    elseif hit.double then
      mouse.held = nil
      type_send_level(track, send)
    elseif hit.press then
      common.drag = { id = id, undo = "Send level", start = place }
    elseif hit.held and hit.moved and common.is_dragging(id) then
      local drag = common.drag
      local way = mouse.shift and PIXELS_FOR_ALL_FINE or PIXELS_FOR_ALL
      drag.now = max(0, min(1, drag.start - hit.dy / U.k / way))
      r.SetTrackSendUIVol(track, send.ui_index, from_knob(drag.now), DRAGGING)
      U.dirty = true
    end
    if hit.release and common.is_dragging(id) then
      local place_now = common.drag.now
      if place_now then
        r.SetTrackSendUIVol(track, send.ui_index, from_knob(place_now), DRAG_END)
      end
      common.drag = nil
    end
  end

  function routing.send(id, track, send, x, y, width)
    local knob = U.size("sendknob")
    draw_send_name(id, track, send, x, y, width - knob - px(2))
    draw_send_knob(id, track, send, x + width - knob, y, knob)
  end

  -- the slot behind the last send. low: only its upper rim is shown, no place for a knob
  function routing.free_send(id, track, x, y, width, low, is_first)
    local knob = U.size("sendknob")
    common.free_slot(id, x, y, width - knob - px(2), px(low and 9 or SLOT), {
      text = is_first and "Send" or nil,
      tip = "New send",
      low = low,
      open_menu = function(menu_x, menu_y)
        U.menu(new_send_menu(track), menu_x, menu_y)
      end,
    })
    if not low then
      local knob_y = y + (px(SLOT) - knob) // 2
      U.box(x + width - knob, knob_y, knob, knob, knob // 2, COLOR.empty)
    end
  end

  -- ---------------- Groups ----------------
  -- REAPER has groups for each property by itself. Ours take volume, mute and solo together.
  local GROUP_KEYS =
    { "VOLUME_LEAD", "VOLUME_FOLLOW", "MUTE_LEAD", "MUTE_FOLLOW", "SOLO_LEAD", "SOLO_FOLLOW" }
  local ALL_GROUPS = 0xFFFFFFFF
  local GROUPS, GROUPS_IN_MENU = 32, 16
  local GROUPS_WITH_HIDE_COMMAND = 9

  local function group_bit(group)
    return 1 << (group - 1)
  end

  -- the groups of a track as a number, one bit for each
  function routing.group_bits(track)
    local bits = 0
    for _, key in ipairs(GROUP_KEYS) do
      bits = bits | r.GetSetTrackGroupMembership(track, key, 0, 0)
    end
    return bits & ALL_GROUPS
  end

  -- "Group 3", or with its name and this prefix: "3: Drums"
  local function group_label(group, prefix)
    local _, name = r.GetSetProjectInfo_String(0, "TRACK_GROUP_NAME:" .. group, "", false)
    if name == "" then
      return "Group " .. group
    end
    return prefix .. group .. ": " .. name
  end

  -- the groups of the track can be hidden, those that have a command for it
  local function add_hide_entries(menu, bits)
    local is_first = true
    for group = 1, GROUPS_WITH_HIDE_COMMAND do
      local command = r.NamedCommandLookup("_RSREAPERTINO_HIDE_GROUP_" .. group)
      if bits & group_bit(group) ~= 0 and command ~= 0 then
        if is_first then
          menu[#menu + 1] = { "-" }
          is_first = false
        end
        local function hide()
          r.Main_OnCommand(command, 0)
        end
        menu[#menu + 1] = { "Hide/Show " .. group_label(group, "Group "), hide }
      end
    end
  end

  local function open_group_menu(track, bits, x, y)
    local tracks = selected_with(track)
    local function setter(undo, mask, value)
      return function()
        U.change(undo, function()
          for _, each_track in ipairs(tracks) do
            for _, key in ipairs(GROUP_KEYS) do
              r.GetSetTrackGroupMembership(each_track, key, mask, value)
            end
          end
        end)
      end
    end
    local menu = {
      { "No Group", setter("Leave groups", ALL_GROUPS, 0), on = bits == 0 },
      { "-" },
    }
    for group = 1, GROUPS_IN_MENU do
      local bit = group_bit(group)
      local is_member = bits & bit ~= 0
      local change
      if is_member then
        change = setter("Leave group " .. group, bit, 0)
      else
        change = setter("Join group " .. group, bit, bit)
      end
      menu[#menu + 1] = { group_label(group, "Group "), change, on = is_member }
    end
    add_hide_entries(menu, bits)
    menu[#menu + 1] = { "-" }
    menu[#menu + 1] = {
      "Group Settings…",
      function()
        U.change("Select track", function()
          if not r.IsTrackSelected(track) then
            r.SetOnlyTrackSelected(track)
          end
        end)
        r.Main_OnCommand(ACTION_GROUP_SETTINGS, 0)
      end,
    }
    U.menu(menu, x, y)
  end

  function routing.group(id, track, x, y, width)
    local bits = routing.group_bits(track)
    local groups = {}
    for group = 1, GROUPS do
      if bits & group_bit(group) ~= 0 then
        groups[#groups + 1] = group
      end
    end
    local text = table.concat(groups, ", ")
    if #groups == 0 then
      text = "Group"
    elseif #groups == 1 then
      text = group_label(groups[1], "")
    end

    local height = px(SLOT)
    local tip = "Group: volume, mute and solo of its tracks go together"
    local hit = U.hit(id, x, y, width, height, tip)
    U.box(x, y, width, height, px(ROUND), #groups > 0 and COLOR.button or COLOR.empty)
    if hit.over then
      U.box(x, y, width, height, px(ROUND), COLOR.hover, 0.07)
    end
    local ink = COLOR.empty_text
    if #groups > 0 then
      ink = COLOR.button_text
    elseif hit.over then
      ink = COLOR.dim
    end
    U.text(text, x + px(3), y, width - px(6), height, 11, ink, "c")
    if hit.press then
      mouse.held = nil
      open_group_menu(track, bits, x, y + height)
    end
  end

  return routing
end
