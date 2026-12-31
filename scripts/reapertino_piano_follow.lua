-- The piano roll shows the region that a script selects. Used by the commands that select regions
-- (reapertino_core_region_select.lua) and by the List Editors.
--
-- After a moment without a selected region REAPER's piano roll does not follow the first one that a
-- script selects. A click it does follow, and a selection that comes with an undo step. It also
-- follows when a region was selected just before, and was not deselected by SetMediaItemSelected.
local r = reaper

-- Call it just before a script selects regions. item: one of them. It changes nothing that can be
-- seen. Another region than one of them would not do: SelectAllMediaItems leaves regions on hidden
-- tracks selected
return function(item)
  if r.CountSelectedMediaItems(0) == 0 and r.MIDIEditor_GetActive() then
    r.SetMediaItemSelected(item, true)
    r.SelectAllMediaItems(0, false)
  end
end
