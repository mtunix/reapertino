-- Smart Controls, part of the engine: changing the layout of a plug-in on one track. The result is
-- an own layout, kept with the track. Loaded by reapertino_smart_engine.lua.
--
-- All functions return false when nothing has changed. They are called inside U.change, which makes
-- the undo step.
local min = math.min

local MAX_CONTROLS = 32 -- per plug-in
local GROUP_FOR_NEW = "My Controls" -- where a new control goes

return function(E)
  -- Keeps these groups as the own layout of a block. nil: removes the own layout, so the plug-in is
  -- back to its standard or prepared one
  local function store(track, block, groups)
    local chain = E.chain(track)
    local plugin
    for _, one in ipairs(chain) do
      if one.guid == block.guid then
        plugin = one
      end
    end
    if not plugin then
      return false
    end
    local records, old = {}, nil
    for _, record in ipairs(E.records(track, chain)) do
      if record.guid == plugin.guid then
        old = old or record
      else
        records[#records + 1] = record
      end
    end
    -- one plug-in has one record: what is left on the track where it was before goes
    E.record_elsewhere(track, plugin.guid, function(other, other_records, record)
      old = old or record
      local others = {}
      for _, one in ipairs(other_records) do
        if one.guid ~= plugin.guid then
          others[#others + 1] = one
        end
      end
      E.write_records(other, others, E.chain(other))
      return false -- there may be more of them
    end)
    if groups then
      if old and E.same_groups(old.groups, groups) then
        return false
      end
      records[#records + 1] = { guid = plugin.guid, key = plugin.key, groups = groups }
    elseif not old then
      return false
    end
    E.write_records(track, records, chain)
    return true
  end

  -- change(groups) gets a copy of the whole layout of a block and changes it, or returns false
  function E.edit(track, block, change)
    if not E.there(track, block) then
      return false
    end
    local groups = E.copy(block.def)
    if change(groups) == false then
      return false
    end
    for i = #groups, 1, -1 do
      if #groups[i] == 0 then
        table.remove(groups, i)
      end
    end
    return store(track, block, groups)
  end

  -- back to the standard, prepared or automatic layout
  function E.reset(track, block)
    if block.source ~= "own" then
      return false
    end
    return store(track, block, nil)
  end

  -- the control of a layout in a copy of its groups, or nil
  function E.at(groups, control)
    local group = groups[control.at[1]]
    return group and group[control.at[2]]
  end

  -- a parameter as a target for a control of this block, or nil
  function E.target(track, block, plugin, param)
    local target = E.describe(track, plugin, param)
    if not target then
      return nil
    end
    if plugin.guid ~= block.guid then
      target.guid, target.key = plugin.guid, plugin.key
    end
    return target
  end

  -- Target number k of a control becomes this parameter. k may be one more than there are, for
  -- another one
  function E.assign(track, control, k, plugin, param)
    return E.edit(track, control.block, function(groups)
      local kept = E.at(groups, control)
      local target = E.target(track, control.block, plugin, param)
      if not kept or not target then
        return false
      end
      local targets = kept.maps
      if #targets >= E.MAX_TARGETS and k > #targets then
        return false
      end
      local old = targets[k]
      if old and old.ident == target.ident and old.guid == target.guid then
        return false
      end
      targets[min(k, #targets + 1)] = target
      -- a new meaning: its name and kind are those of the parameter
      if #targets == 1 then
        kept.label, kept.live, kept.kind, kept.curve = "", nil, nil, 1
      end
    end)
  end

  local function group_for_new(groups)
    local found
    for _, group in ipairs(groups) do
      if group.title == GROUP_FOR_NEW then
        found = group
      end
    end
    if not found then
      found = { title = GROUP_FOR_NEW }
      groups[#groups + 1] = found
    end
    return found
  end

  -- a new control at the end of a group. group: its number, nil: in "My Controls".
  -- -> true, or false and why
  function E.add_control(track, block, plugin, param, group)
    local count = 0
    for _, one in ipairs(block.def) do
      count = count + #one
    end
    if count >= MAX_CONTROLS then
      return false, "There is room for " .. MAX_CONTROLS .. " controls per plug-in."
    end
    return E.edit(track, block, function(groups)
      local target = E.target(track, block, plugin, param)
      if not target then
        return false
      end
      local controls = group and groups[group] or group_for_new(groups)
      controls[#controls + 1] = { label = "", curve = 1, maps = { target } }
    end)
  end
end
