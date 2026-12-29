-- Smart Controls, part of the engine: layouts as a text, for the track and for the files of the
-- user's standards. Loaded by reapertino_smart_engine.lua.
--
-- The text only gets read, never run: a project may come from somebody else. It begins with the
-- version "1;", then come lines that are separated by ";". A letter says what a line is:
--
--   T guid                                    the track that the text was written for
--   S guid key guid key ...                   all plug-ins of that track in their order
--   F guid key                                a plug-in, its layout follows
--   G title                                   a group of controls
--   C label kind curve live                   a control of that group, "-" for no kind
--   M ident name nth lo hi def [guid key]     a parameter that the control turns, "-" for no def.
--                                             With guid and key it is in another plug-in of the track
--
-- Words from the user or a plug-in begin with ' and are escaped like in web addresses.
-- Every project that was saved with controls of its own has this text: older versions must stay
-- readable.
local floor, max, min = math.floor, math.max, math.min

local VERSION = "1"
-- how much is read, because the text may come from somebody else. bytes: of the whole text,
-- word: of one word
local LIMIT = {
  plugins = 64,
  groups = 64,
  controls = 64,
  targets = 8,
  chain = 512,
  word = 300,
  bytes = 1 << 20,
}
local KNOWN_KIND = { switch = true, menu = true, knob = true }

return function(E)
  E.MAX_TARGETS = LIMIT.targets

  -- ---------------- Writing ----------------

  function E.escape(word)
    local escaped = tostring(word or ""):gsub("[^%w._-]", function(char)
      return ("%%%02X"):format(char:byte())
    end)
    return "'" .. escaped
  end
  local escape = E.escape

  local function number_word(value)
    return value and ("%.6g"):format(value) or "-"
  end

  local function target_line(target)
    local line = ("M %s %s %d %s %s %s"):format(
      escape(target.ident),
      escape(target.name),
      target.nth or 1,
      number_word(target.lo),
      number_word(target.hi),
      number_word(target.def)
    )
    if target.guid then
      line = line .. (" %s %s"):format(escape(target.guid), escape(target.key))
    end
    return line
  end

  -- adds the lines of a layout to a list
  local function add_groups(lines, groups)
    for _, group in ipairs(groups) do
      lines[#lines + 1] = "G " .. escape(group.title)
      for _, control in ipairs(group) do
        lines[#lines + 1] = ("C %s %s %s %s"):format(
          escape(control.label),
          control.kind or "-",
          control.curve or 1,
          escape(control.live)
        )
        for _, target in ipairs(control.maps) do
          lines[#lines + 1] = target_line(target)
        end
      end
    end
  end

  -- The text of several layouts. records: list of {guid, key, groups}. For the text of a track also
  -- its GUID and its plug-ins (E.chain); between: what stands between two lines
  function E.write_text(records, track_guid, chain, between)
    local lines = { VERSION }
    if track_guid then
      lines[#lines + 1] = "T " .. escape(track_guid)
      local words = { "S" }
      for _, plugin in ipairs(chain) do
        words[#words + 1] = escape(plugin.guid)
        words[#words + 1] = escape(plugin.key)
      end
      lines[#lines + 1] = table.concat(words, " ")
    end
    -- the oldest ones go when there are too many
    for i = max(1, #records - LIMIT.plugins + 1), #records do
      local record = records[i]
      lines[#lines + 1] = ("F %s %s"):format(escape(record.guid), escape(record.key))
      add_groups(lines, record.groups)
    end
    return table.concat(lines, between or ";")
  end

  -- ---------------- Reading ----------------

  -- a word without its escapes, not too long; nil when it is none
  local function read_word(word)
    if not word or word:sub(1, 1) ~= "'" then
      return nil
    end
    word = word:sub(2):gsub("%%(%x%x)", function(hex)
      return string.char(tonumber(hex, 16))
    end)
    if #word > LIMIT.word then
      -- not in the middle of a character
      word = word:sub(1, LIMIT.word):gsub("[\xC0-\xFF][\x80-\xBF]*$", "")
    end
    return word
  end

  -- a number from 0 to 1, or the one that is given for "none"
  local function read_unit(word, none)
    local value = tonumber(word)
    if not value or value ~= value then
      return none
    end
    return max(0, min(1, value))
  end

  local function read_count(word)
    local value = tonumber(word)
    if value and value >= 1 and value <= 1e6 then
      return floor(value)
    end
    return 1
  end

  local function read_control(words)
    local live = read_word(words[5])
    return {
      label = read_word(words[2]) or "",
      kind = KNOWN_KIND[words[3]] and words[3] or nil,
      curve = max(1, min(4, tonumber(words[4]) or 1)),
      live = live ~= "" and live or nil,
      maps = {},
    }
  end

  local function read_target(words)
    return {
      ident = read_word(words[2]),
      name = read_word(words[3]),
      nth = read_count(words[4]),
      lo = read_unit(words[5], 0),
      hi = read_unit(words[6], 1),
      def = read_unit(words[7]),
      guid = read_word(words[8]),
      key = read_word(words[9]),
    }
  end

  local function remove_empty_groups(record)
    for i = #record.groups, 1, -1 do
      if #record.groups[i] == 0 then
        table.remove(record.groups, i)
      end
    end
  end

  -- a text -> list of {guid, key, groups}, with owner = GUID of the track it was written for and
  -- seq = list of {guid, key}, the plug-ins of that track. What cannot be read is left out
  function E.read_text(text)
    local records = { seq = {} }
    if text:sub(1, 2) ~= VERSION .. ";" then
      return records
    end
    -- what the next line belongs to
    local record, group, control
    for line in text:sub(3, LIMIT.bytes):gmatch("[^;\n]+") do
      -- A long text is only taken apart where it counts, that saves a lot of time
      local letter = line:match("^%s*(%a)")
      local words = {}
      if letter == "C" and not (record and record.control_count < LIMIT.controls) then
        control = nil
      elseif letter ~= "M" or control then
        for word in line:gmatch("%S+") do
          words[#words + 1] = word
        end
      end
      letter = words[1]

      if letter == "T" then
        records.owner = read_word(words[2])
      elseif letter == "S" then
        for i = 2, min(#words - 1, 2 * LIMIT.chain), 2 do
          records.seq[#records.seq + 1] =
            { guid = read_word(words[i]) or "", key = read_word(words[i + 1]) or "" }
        end
      elseif letter == "F" then
        if #records >= LIMIT.plugins then
          break
        end
        record = {
          guid = read_word(words[2]) or "",
          key = read_word(words[3]) or "",
          groups = {},
          control_count = 0,
        }
        records[#records + 1] = record
        group, control = nil, nil
      elseif letter == "G" and record and #record.groups < LIMIT.groups then
        group = { title = read_word(words[2]) or "" }
        record.groups[#record.groups + 1] = group
        control = nil
      elseif letter == "C" and group then
        control = read_control(words)
        group[#group + 1] = control
        record.control_count = record.control_count + 1
      elseif letter == "M" and control and #control.maps < LIMIT.targets then
        local target = read_target(words)
        if target.ident and target.name then
          control.maps[#control.maps + 1] = target
        end
      end
    end
    for _, one in ipairs(records) do
      remove_empty_groups(one)
    end
    return records
  end

  -- ---------------- One layout ----------------

  -- one layout as a text without a plug-in, and back
  function E.pack(groups)
    return E.write_text({ { guid = "", key = "", groups = groups } })
  end
  function E.unpack(text)
    local records = E.read_text(text)
    return records[1] and records[1].groups
  end

  function E.same_groups(groups, others)
    local lines, other_lines = {}, {}
    add_groups(lines, groups)
    add_groups(other_lines, others)
    return table.concat(lines, ";") == table.concat(other_lines, ";")
  end

  function E.copy(groups)
    local copied = {}
    for i, group in ipairs(groups) do
      copied[i] = { title = group.title }
      for j, control in ipairs(group) do
        local new = {
          label = control.label,
          kind = control.kind,
          curve = control.curve,
          live = control.live,
          maps = {},
        }
        for k, target in ipairs(control.maps) do
          new.maps[k] = {}
          for field, value in pairs(target) do
            new.maps[k][field] = value
          end
        end
        copied[i][j] = new
      end
    end
    return copied
  end
end
