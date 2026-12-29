-- What all parts of the inspector use: questions about tracks, one undo step for many tracks or
-- regions, numbers as text, the menu of inputs, the note of what the mouse is dragging, and the
-- buttons and free slots of the channel strips.
-- Loaded by reapertino_panel_inspector.lua, which passes the table "inspector" (see there) from file
-- to file.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

return function(inspector)
  local U, plugins = inspector.U, inspector.plugins
  local COLOR, mouse, px = U.c, U.mouse, U.px
  local common = {}

  -- With thousands of selected regions only the first ones are looked at to tell whether all have
  -- the same value. A change still reaches all of them.
  common.MOST_COMPARED = 500

  -- ---------------- Dragging ----------------
  -- common.drag is nil, or what the mouse is dragging:
  --   id, track    the control, and the track it belongs to in a channel strip
  --   undo         the text of the undo step
  --   now          the new value of a knob or fader, nil until the mouse has moved
  --   moved, offset, steps   the same for number fields and positions, see
  --                          reapertino_inspector_settings.lua and reapertino_inspector_region.lua
  -- Each control adds what it needs to know about the start.
  common.drag = nil

  function common.is_dragging(id, track)
    local drag = common.drag
    return drag ~= nil and drag.id == id and drag.track == track
  end

  -- A control that was dragged may not be shown any more when the mouse lets go. What it has changed
  -- still needs its undo step.
  function common.finish_lost_drag()
    local drag = common.drag
    if not drag or (mouse.held and not mouse.released) then
      return
    end
    if drag.now or (drag.moved and drag.offset ~= 0) then
      r.Undo_OnStateChangeEx2(0, "ReaPertino: " .. drag.undo, -1, -1)
    end
    common.drag = nil
  end

  -- ---------------- Numbers and text ----------------
  local SILENCE = -150 -- dB, stands for minus infinity

  function common.to_db(volume)
    if volume > 1e-8 then
      return 20 * math.log(volume, 10)
    end
    return SILENCE
  end

  function common.from_db(db)
    if db <= SILENCE then
      return 0
    end
    return 10 ^ (db / 20)
  end

  -- a function that writes a number in this format, never as "-0"
  function common.decimals(format)
    return function(value)
      local text = string.format(format, value)
      if tonumber(text) == 0 then
        text = text:gsub("^-", "")
      end
      return text
    end
  end

  -- whole numbers with their sign: "+7", "0", "-7"
  function common.signed(value)
    if value < 0 then
      value = floor(value - 0.5 + (1 - 1e-9)) -- a half goes away from zero, as above it
    else
      value = floor(value + 0.5)
    end
    return value > 0 and "+" .. value or tostring(value)
  end

  -- the number in a typed text, with a point or a comma. nil when there is none
  function common.parse_number(text)
    local number = text:gsub(",", "."):match("[+-]?%d*%.?%d+")
    return number and tonumber(number)
  end

  -- Lets the user type in the place of the control "id". done(text) is called only when the text is
  -- a new one: a click beside the line must not round a value or empty the names of several regions.
  function common.ask(id, text, done)
    U.type(id, text, function(typed)
      if typed ~= text then
        done(typed)
      end
    end)
  end

  -- ---------------- Changes ----------------
  -- One undo step for a change of several tracks or regions. change(thing) returns false when it
  -- changed nothing; without any change there is no undo step.
  function common.change_each(undo, things, change)
    U.change(undo, function()
      local any = false
      for _, thing in ipairs(things) do
        if change(thing) ~= false then
          any = true
        end
      end
      return any
    end)
  end

  -- A change in the panel goes to all selected tracks when the shown track is one of them.
  function common.selected_with(track)
    if track == r.GetMasterTrack(0) or not r.IsTrackSelected(track) then
      return { track }
    end
    local tracks = {}
    for i = 0, r.CountSelectedTracks(0) - 1 do
      tracks[#tracks + 1] = r.GetSelectedTrack(0, i)
    end
    return tracks
  end

  -- false, with a message in the panel, while the track is frozen
  function common.can_change_plugins(track)
    local why_not = plugins.frozen(track)
    if why_not then
      U.say(why_not, true)
      return false
    end
    return true
  end

  function common.rename_track(track, id)
    local _, old = r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
    common.ask(id, old, function(name)
      if common.track_exists(track) then
        U.change("Rename track", function()
          r.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
        end)
      end
    end)
  end

  -- ---------------- Tracks ----------------
  function common.track_value(track, key)
    return r.GetMediaTrackInfo_Value(track, key)
  end
  local track_value = common.track_value

  -- the same for flags and other whole numbers
  function common.track_integer(track, key)
    return floor(r.GetMediaTrackInfo_Value(track, key))
  end
  local track_integer = common.track_integer

  function common.track_exists(track)
    return track and r.ValidatePtr(track, "MediaTrack*")
  end

  function common.track_name(track)
    if track == r.GetMasterTrack(0) then
      return "Stereo Out"
    end
    local _, name = r.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
    if name ~= "" then
      return name
    end
    return "Track " .. track_integer(track, "IP_TRACKNUMBER")
  end

  -- the sends of a track to other tracks
  function common.sends(track)
    local sends = {}
    -- the functions with "UI" in their name count the hardware outputs first
    local hardware = r.GetTrackNumSends(track, 1)
    for i = 0, r.GetTrackNumSends(track, 0) - 1 do
      local _, volume = r.GetTrackSendUIVolPan(track, hardware + i)
      sends[#sends + 1] = {
        index = i,
        ui_index = hardware + i,
        target = r.GetTrackSendInfo_Value(track, 0, i, "P_DESTTRACK"),
        volume = volume,
        muted = r.GetTrackSendInfo_Value(track, 0, i, "B_MUTE") == 1,
        mode = floor(r.GetTrackSendInfo_Value(track, 0, i, "I_SENDMODE")),
      }
    end
    return sends
  end

  local function master_output_name(master)
    if r.GetTrackNumSends(master, 1) == 0 then
      return "No Output"
    end
    local MONO, CHANNEL = 1024, 511 -- parts of I_DSTCHAN
    local output = floor(r.GetTrackSendInfo_Value(master, 1, 0, "I_DSTCHAN"))
    local first = (output & CHANNEL) + 1
    if output & MONO ~= 0 then
      return "Out " .. first
    end
    return ("Out %d-%d"):format(first, first + 1)
  end

  -- where the sound of a track goes: a track or nil, and the name to show
  function common.output_of(track)
    local master = r.GetMasterTrack(0)
    if track == master then
      return nil, master_output_name(master)
    end
    if track_value(track, "B_MAINSEND") == 1 then
      local stack = r.GetParentTrack(track)
      if stack then
        return stack, common.track_name(stack)
      end
      return master, "Stereo Out"
    end
    if r.GetTrackNumSends(track, 1) > 0 then
      return nil, "Hardware"
    end
    return nil, "No Output"
  end

  -- REAPER's colour number -> {red, green, blue}, or nil when the thing has no colour of its own
  function common.color_of(native)
    if native & 0x1000000 == 0 then
      return nil
    end
    local red, green, blue = r.ColorFromNative(native & 0xFFFFFF)
    return { red, green, blue }
  end

  -- ---------------- Record input of a track ----------------
  -- REAPER keeps it as one number, I_RECINPUT: below 0 is no input. For audio it is the channel
  -- plus one of the flags; for MIDI the flag, the device and the channel.
  common.INPUT_STEREO = 1024
  common.INPUT_MULTICHANNEL = 2048
  common.INPUT_MIDI = 4096
  common.INPUT_MIDI_CHANNEL = 31 -- the bits with the channel, 0 = all
  local STEREO, MULTICHANNEL, MIDI =
    common.INPUT_STEREO, common.INPUT_MULTICHANNEL, common.INPUT_MIDI
  local AUDIO_CHANNEL = 511
  local DEVICE_SHIFT, DEVICE_BITS = 5, 63
  local ALL_DEVICES, VIRTUAL_KEYBOARD = 63, 62
  local MOST_AUDIO_INPUTS = 64 -- in the menu

  -- device and channel, nil when it is no MIDI input
  function common.midi_input(input)
    if input & MIDI == 0 then
      return nil
    end
    return input >> DEVICE_SHIFT & DEVICE_BITS, input & common.INPUT_MIDI_CHANNEL
  end

  local function midi_device_name(device)
    if device == ALL_DEVICES then
      return "All MIDI"
    elseif device == VIRTUAL_KEYBOARD then
      return "Keyboard"
    end
    local ok, name = r.GetMIDIInputName(device, "")
    if ok and name ~= "" then
      return name
    end
    return "MIDI " .. device + 1
  end

  -- the name to show, and whether it is a MIDI input
  function common.input_name(track)
    local input = track_integer(track, "I_RECINPUT")
    if input < 0 then
      return "No Input", false
    end
    local device = common.midi_input(input)
    if device then
      return midi_device_name(device), true
    end
    local channel = (input & AUDIO_CHANNEL) + 1
    if input & MULTICHANNEL ~= 0 then
      return "Input " .. channel .. " …", false
    elseif input & STEREO ~= 0 then
      return ("In %d-%d"):format(channel, channel + 1), false
    end
    return "Input " .. channel, false
  end

  function common.open_input_menu(track, x, y)
    local input = track_integer(track, "I_RECINPUT")
    local tracks = common.selected_with(track)
    local function entry(name, new, is_on)
      return {
        name,
        function()
          common.change_each("Track input", tracks, function(each_track)
            r.SetMediaTrackInfo_Value(each_track, "I_RECINPUT", new)
          end)
        end,
        on = is_on,
      }
    end

    local mono, stereo, midi = {}, {}, {}
    local audio_inputs = r.GetNumAudioInputs()
    for i = 0, min(audio_inputs, MOST_AUDIO_INPUTS) - 1 do
      local name = r.GetInputChannelName(i) or ""
      name = name ~= "" and ("Input %d: %s"):format(i + 1, name) or "Input " .. i + 1
      mono[#mono + 1] = entry(name, i, input == i)
      if i + 1 < audio_inputs then
        local pair = STEREO | i
        stereo[#stereo + 1] = entry(("Input %d-%d"):format(i + 1, i + 2), pair, input == pair)
      end
    end
    if #mono == 0 then
      mono[1] = { "No audio inputs", off = true }
    end

    -- another device keeps the MIDI channel
    local device_now, channel = common.midi_input(max(input, 0))
    local function midi_entry(name, device)
      local new = MIDI | device << DEVICE_SHIFT | (channel or 0)
      return entry(name, new, input >= 0 and device_now == device)
    end
    midi[1] = midi_entry("All MIDI Inputs", ALL_DEVICES)
    midi[2] = midi_entry("Computer Keyboard", VIRTUAL_KEYBOARD)
    for i = 0, r.GetNumMIDIInputs() - 1 do
      local ok, name = r.GetMIDIInputName(i, "")
      if ok then
        midi[#midi + 1] = midi_entry(name, i)
      end
    end

    U.menu({
      entry("No Input", -1, input < 0),
      { "-" },
      { "Mono", sub = mono },
      { "Stereo", sub = stereo },
      { "MIDI", sub = midi },
    }, x, y)
  end

  -- ---------------- Buttons and slots of a channel strip ----------------
  common.SLOT = 20 -- height of a slot and of nearly all buttons
  common.ROUND = 5 -- radius of their corners

  -- A button. Returns the answer of U.hit(). look is nil or a table with
  --   color, ink   of the button and of its text
  --   bold         larger and bolder letters, for M, S and R
  --   half         "left" or "right" for one half of a pair: its inner corners are square
  function common.button(id, x, y, width, height, text, tip, look)
    look = look or {}
    local hit = U.hit(id, x, y, width, height, tip)
    local radius = px(common.ROUND)
    U.box(x, y, width, height, radius, look.color or COLOR.button, 1, look.half)
    if hit.over then
      U.box(x, y, width, height, radius, COLOR.hover, hit.held and 0.16 or 0.08, look.half)
    end
    local margin = width < px(24) and 1 or px(2)
    local write = look.bold and U.bold or U.text
    local size = look.bold and 12 or 11
    local ink = look.ink or COLOR.button_text
    write(text, x + margin, y, width - 2 * margin, height, size, ink, "c")
    return hit
  end

  -- A slot with nothing in it: a click opens a menu. slot is a table with
  --   text        the name of an empty list, "Send" for example. Without it a plus appears under the
  --               mouse
  --   tip         the help text
  --   open_menu   function(x, y)
  --   low         it is only the lower rim of the list, so it answers a bit further down than it looks
  --   on_ground   it stands on a dark ground already
  function common.free_slot(id, x, y, width, height, slot)
    local reach = slot.low and px(6) or 0
    local hit = U.hit(id, x, y, width, height + reach, slot.tip)
    local radius = min(px(common.ROUND), height // 2)
    if not slot.on_ground then
      U.box(x, y, width, height, radius, COLOR.empty)
    end
    if hit.over then
      U.box(x, y, width, height, radius, COLOR.hover, 0.07)
    end
    if slot.text then
      local ink = hit.over and COLOR.dim or COLOR.empty_text
      U.text(slot.text, x + px(3), y, width - px(6), height, 11, ink, "c")
    elseif hit.over then
      U.icon("i_plus", x, y, width, height, 0.7)
    end
    if hit.press then
      mouse.held = nil
      slot.open_menu(x, y + height)
    end
  end

  return common
end
